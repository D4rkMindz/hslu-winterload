import datetime as dt
from typing import TYPE_CHECKING

import pandas as pd

from winterload.forecast.features.completeness import DAY_CHECK_LOOKBACK, implausible_days, implausible_load
from winterload.forecast.features.dataset import TARGET_COLUMN

if TYPE_CHECKING:
    from winterload.storage import Storage

ENERGY_LOAD_TABLE = "energy_load"


class LoadRepository:
    def __init__(self, storage: Storage) -> None:
        self._storage = storage

    def stored_day(self, day: dt.date) -> pd.DataFrame:
        """The rows of one UTC day exactly as stored, to compare with what the source says now."""
        return self._storage.read_range(ENERGY_LOAD_TABLE, day, day + dt.timedelta(days=1))

    def hourly(self, start: dt.date, end: dt.date) -> pd.Series:
        """One value per UTC hour in `[start, end)`, NaN where no plausible reading exists: outside the bounds, or
        on a broken day (`implausible_days`, judged against the year before `start`). The store keeps the raw rows,
        so a changed rule needs no backfill."""
        # shortcut: the year before `start` is itself judged only by its jumps and the year it reaches, so a reading
        # from 2024 on can reject a few more days than one from last week; read from 2024 if that ever matters.
        lookback = start - DAY_CHECK_LOOKBACK
        load = self._storage.read_range(ENERGY_LOAD_TABLE, lookback, end)
        # Rows stored before a bound existed stay in the store until a forced backfill, so never read them.
        load = load.loc[~implausible_load(load)]
        load = load.groupby("event_timestamp", as_index=False)[TARGET_COLUMN].mean()
        series = load.set_index("event_timestamp")[TARGET_COLUMN].sort_index()
        full_index = pd.date_range(pd.Timestamp(lookback, tz="UTC"), pd.Timestamp(end, tz="UTC"), freq="h",
                                   inclusive="left")
        series = series.reindex(full_index)
        series = series.mask(implausible_days(series))
        return series.loc[pd.Timestamp(start, tz="UTC"):]
