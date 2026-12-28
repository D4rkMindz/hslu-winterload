"""Backfills energy_load_stats with realised Swiss system load from ENTSO-E, one Parquet file
per day under energy_load/ -- same resumable layout as weather_forecast_backfill.py, so a long backfill
checkpoints as it goes and rerunning the same command resumes by skipping any day that already
has a file.
"""

import datetime as dt

import pandas as pd

# Must run before `fsspec` is imported by anything below (incl. transitively via feast/dask):
# fsspec snapshots its env-var config (FSSPEC_S3_*) at first import, so loading .env any later
# leaves the SeaweedFS S3 credentials unset and historical retrieval fails with NoCredentialsError.
from winterload.config import settings  # noqa: F401
from winterload.forecast.features.completeness import LOAD_CEILING_MW, LOAD_FLOOR_MW, implausible_load, revision
from winterload.pipeline.features import BackfillPipeline, retry
from winterload.repository.load import LoadRepository
from winterload.source.entso_e import EnergyLoadRecord, EntsoE

FEATURE_COLUMNS = ["event_timestamp", "bidding_zone_id", "quantity", "unit"]


def _valid_hours(load: pd.DataFrame) -> int:
    return load.loc[~implausible_load(load), "event_timestamp"].dt.floor("h").nunique() if len(load) else 0


class EnergyLoadBackfill(BackfillPipeline):
    name = "energy_load_stats"
    table = "energy_load"

    def load_day(self, target_day: dt.date, client: EntsoE) -> list[EnergyLoadRecord]:
        start = dt.datetime.combine(target_day, dt.time.min)
        end = dt.datetime.combine(target_day + dt.timedelta(days=1), dt.time.min) - dt.timedelta(seconds=1)
        return client.get_load(start_date=start, end_date=end)

    def transform_day(self, energy_loads: list[EnergyLoadRecord]) -> pd.DataFrame:
        """One row per load measurement ENTSO-E reports for `target_day`."""
        result = pd.DataFrame(energy_loads).rename(
            columns={"timestamp": "event_timestamp", "bidding_zone": "bidding_zone_id"}
        )
        return result[FEATURE_COLUMNS]

    def expected_rows(self, day: dt.date) -> int:
        # ENTSO-E days are UTC days, so the check counts distinct hours.
        return 24

    def run(self, start_date: dt.date, end_date: dt.date, force: bool = False) -> None:
        today = dt.datetime.now(dt.UTC).date()
        client = EntsoE()
        written = skipped = failed = 0
        day = start_date
        while day <= end_date:
            self.logger.info("%s: processing %s (%s to %s)", self.name, day, start_date, end_date)
            exists = self.day_exists(day)
            if not force and exists:
                skipped += 1
                day += dt.timedelta(days=1)
                continue
            checks: list[bool] = []
            kept: list[dt.date] = []

            def backfill_day() -> None:
                frame = self.transform_day(self.load_day(day, client))
                implausible = implausible_load(frame)
                if implausible.any():
                    self.logger.error("%s: %s drops %s load hour(s) outside %s..%s MW: %s", self.name, day,
                                      int(implausible.sum()), LOAD_FLOOR_MW, LOAD_CEILING_MW,
                                      ", ".join(str(t) for t in frame.loc[implausible, "event_timestamp"]))
                frame = frame.loc[~implausible]
                if force and exists:
                    stored = LoadRepository(self.storage).stored_day(day)
                    held = _valid_hours(stored)
                    # The source can get worse: a re-fetch emptied 12. and 14.12.2026, and four days had no forecast.
                    if held > _valid_hours(frame):
                        self.logger.warning("%s: kept the stored %s with %s valid hour(s), the source now has %s",
                                            self.name, day, held, _valid_hours(frame))
                        checks.append(self.check_day(held, day, today))
                        kept.append(day)
                        return
                    change = revision(stored, frame)
                    if change is not None and change > 0.01:
                        self.logger.info("%s: %s was revised by the source, mean change %.1f%%", self.name, day,
                                         change * 100)
                # Keep the partial day: inference needs the hours that exist.
                self.write_day(frame, day)
                checks.append(self.check_day(frame["event_timestamp"].dt.floor("h").nunique(), day, today)
                              and not implausible.any())

            if retry(backfill_day, f"Backfilling {day}") and checks[-1]:
                written += not kept
                skipped += bool(kept)
            else:
                failed += 1
            day += dt.timedelta(days=1)
        self.report(written, skipped, failed)
