"""The forecasts of winterload.pipeline.inference, append-only: a rerun adds rows and never replaces any.
`winterload_forecasts` holds one row per model and hour, `winterload_forecast_runs` one row per run. On BigQuery
the view `winterload_forecasts_latest` (see BigQueryStorage.setup) holds the newest result per model and hour.
"""

import datetime as dt
import uuid
from typing import TYPE_CHECKING

import pandas as pd

from winterload.forecast.inference import ForecastRun, ModelForecast

if TYPE_CHECKING:
    from winterload.storage import Storage

FORECAST_TABLE = "winterload_forecasts"
RUN_TABLE = "winterload_forecast_runs"
ROLES = ("champion", "challenger", "baseline")


def _midnight(day: dt.date) -> dt.datetime:
    return dt.datetime.combine(day, dt.time.min)


class ForecastRepository:
    def __init__(self, storage: Storage) -> None:
        self._storage = storage

    def save(self, run: ForecastRun, forecasts: list[ModelForecast]) -> int:
        """Appends the forecasts, then the run. The run goes last: the latest view joins the two, so it never
        shows the rows of a run that broke off halfway. Returns the number of forecast rows written."""
        rows = [self._rows(run, forecast) for forecast in forecasts if len(forecast.result)]
        if rows:
            self._storage.append(FORECAST_TABLE, pd.concat(rows, ignore_index=True))
        self._storage.append(RUN_TABLE, pd.DataFrame([{
            "id": run.id, "started_at": run.started_at, "completed_at": run.completed_at,
            "target_day": run.target_day, "run_type": run.run_type,
            "kestra_execution_id": run.kestra_execution_id,
        }]))
        return sum(len(frame) for frame in rows)

    def scheduled(self, start: dt.date, end: dt.date, role: str) -> pd.Series:
        """The result of the newest scheduled run per hour in `[start, end)` for `role`, indexed by
        `prediction_time` (UTC). A forecast for day D is made on D-1, so runs are read from `start - 2 days`."""
        empty = pd.Series(dtype="float64", index=pd.DatetimeIndex([], tz="UTC", name="prediction_time"))
        first_run = _midnight(start - dt.timedelta(days=2))
        runs = self._storage.read_appended(RUN_TABLE, "started_at", first_run, _midnight(end))
        if runs.empty or "run_type" not in runs:
            return empty
        runs = runs.loc[runs["run_type"] == "scheduled", ["id", "started_at"]].rename(columns={"id": "run_id"})
        forecasts = self._storage.read_appended(FORECAST_TABLE, "prediction_time", _midnight(start), _midnight(end))
        if runs.empty or forecasts.empty:
            return empty
        joined = forecasts.loc[forecasts["model_role"] == role].merge(runs, on="run_id")
        newest = joined.sort_values("started_at").drop_duplicates("prediction_time", keep="last")
        times = pd.to_datetime(newest["prediction_time"], utc=True)
        index = pd.DatetimeIndex(times, name="prediction_time")
        return pd.Series(newest["result"].to_numpy(), index=index).sort_index()

    def rows(self, start: dt.date, end: dt.date) -> pd.DataFrame:
        """Every forecast row of every run with `prediction_time` in `[start, end)`, with its run's `started_at`
        and `run_type`. Feeds model ids and the newest run per role; `scheduled` picks the result per hour."""
        columns = ["prediction_time", "model_role", "model_id", "result", "run_id", "started_at", "run_type"]
        runs = self._storage.read_appended(RUN_TABLE, "started_at", _midnight(start - dt.timedelta(days=2)),
                                           _midnight(end))
        forecasts = self._storage.read_appended(FORECAST_TABLE, "prediction_time", _midnight(start), _midnight(end))
        if runs.empty or forecasts.empty:
            return pd.DataFrame(columns=columns)
        runs = runs[["id", "started_at", "run_type"]].rename(columns={"id": "run_id"})
        joined = forecasts.merge(runs, on="run_id")
        joined["prediction_time"] = pd.to_datetime(joined["prediction_time"], utc=True)
        return joined[columns].reset_index(drop=True)

    def runs(self, start: dt.date, end: dt.date) -> pd.DataFrame:
        """The runs that started in `[start, end)` with the number of distinct hours each role got."""
        columns = ["id", "started_at", "completed_at", "target_day", "run_type", "kestra_execution_id",
                   *(f"rows_{role}" for role in ROLES)]
        runs = self._storage.read_appended(RUN_TABLE, "started_at", _midnight(start), _midnight(end))
        if runs.empty:
            return pd.DataFrame(columns=columns)
        # A manual run may target an older day, so read around the runs' own target days.
        targets = pd.to_datetime(runs["target_day"]).dt.date
        forecasts = self._storage.read_appended(
            FORECAST_TABLE, "prediction_time", _midnight(targets.min() - dt.timedelta(days=1)),
            _midnight(targets.max() + dt.timedelta(days=2)))
        for role in ROLES:
            of_role = forecasts[forecasts["model_role"] == role] if not forecasts.empty else forecasts
            counts = of_role.groupby("run_id")["prediction_time"].nunique() if not of_role.empty else {}
            runs[f"rows_{role}"] = runs["id"].map(counts).fillna(0).astype(int)
        return runs[columns].sort_values("started_at").reset_index(drop=True)

    @staticmethod
    def _rows(run: ForecastRun, forecast: ModelForecast) -> pd.DataFrame:
        return pd.DataFrame({
            "id": [str(uuid.uuid4()) for _ in range(len(forecast.result))],
            "prediction_time": forecast.prediction_time.reset_index(drop=True),
            "model_id": forecast.model_id,
            "model_role": forecast.model_role,
            "result": forecast.result.astype("float64"),
            "run_id": run.id,
        })
