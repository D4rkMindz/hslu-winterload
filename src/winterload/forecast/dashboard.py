"""The rules and shaping behind the public UI (winterload.api): which days a visitor may ask for, the what-if on
the inputs, and the numbers the pages show. Pure: the API reads the data through the repositories and passes it in.
The guards keep the closed test year (forecast.evaluation.splits.TEST_END) out of everything the UI can show.
"""

import datetime as dt
import math
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_percentage_error

from winterload.forecast.evaluation.splits import TEST_END
from winterload.forecast.features.dataset import ZURICH_TZ, local_day_bounds
from winterload.forecast.model.preliminary import PreliminaryModel

FIRST_OVERVIEW_DAY = TEST_END
# The Zurich day TEST_END starts at 22:00 UTC the day before, inside the test year.
FIRST_FORECAST_DAY = TEST_END + dt.timedelta(days=1)
MAX_RANGE_DAYS = 92
TEMP_OFFSET_RANGE = (-10.0, 10.0)
SCALE_RANGE = (0.0, 200.0)
MLFLOW_UI = "https://mlflow.darker.dev"
# winterload.pipeline.training.champion_challenger's run name
RETRAIN_RUN = "champion_challenger"


class InvalidRequest(ValueError):
    """A visitor asked for a day or range the UI does not serve."""


def validate_overview_range(start: dt.date, end: dt.date, today: dt.date) -> None:
    tomorrow = today + dt.timedelta(days=1)
    if start < FIRST_OVERVIEW_DAY:
        raise InvalidRequest(f"start {start} is before {FIRST_OVERVIEW_DAY}, the first day after the test year.")
    if end > tomorrow:
        raise InvalidRequest(f"end {end} is after tomorrow ({tomorrow}).")
    if start > end:
        raise InvalidRequest(f"start {start} is after end {end}.")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise InvalidRequest(f"The range {start}..{end} is longer than {MAX_RANGE_DAYS} days.")


def validate_forecast_day(day: dt.date, today: dt.date) -> None:
    tomorrow = today + dt.timedelta(days=1)
    if not FIRST_FORECAST_DAY <= day <= tomorrow:
        raise InvalidRequest(f"day {day} is outside {FIRST_FORECAST_DAY}..{tomorrow}.")


def apply_what_if(frame: pd.DataFrame, temp_offset: float, cloud_scale: float, radiation_scale: float,
                  holiday: str) -> pd.DataFrame:
    """A copy of the model inputs with the weather changed; scales are percent. Lags and calendar stay as they
    are, except `holiday_share_ch` for `holiday` = `none` (0) or `full` (1)."""
    if holiday not in ("stored", "none", "full"):
        raise InvalidRequest(f"holiday must be stored, none or full, not {holiday!r}.")
    changed = frame.copy()
    changed["temperature_2m"] = frame["temperature_2m"] + temp_offset
    changed["cloud_cover"] = (frame["cloud_cover"] * cloud_scale / 100).clip(upper=100)
    changed["shortwave_radiation"] = frame["shortwave_radiation"] * radiation_scale / 100
    if holiday != "stored":
        changed["holiday_share_ch"] = 0.0 if holiday == "none" else 1.0
    return changed


def contributions(model: PreliminaryModel, frame: pd.DataFrame) -> tuple[pd.DataFrame, float | None]:
    """Each feature's share of each prediction in MW, and the model's expected value. `frame` must have no NaN
    in the feature columns, or the rows would be forecast from imputed values."""
    columns = model.feature_columns
    if frame.empty:
        return pd.DataFrame(columns=columns), None
    values = model.estimator.predict(frame[columns], pred_contrib=True)
    return pd.DataFrame(values[:, :-1], index=frame.index, columns=columns), float(values[0, -1])


def is_in_sample(day: dt.date, training_end: dt.date | None) -> bool:
    return training_end is not None and day < training_end


def mape_by_model(actual: pd.Series, forecasts: dict[str, pd.Series]) -> dict[str, tuple[float | None, int]]:
    """MAPE and hour count per model over the hours where actual and the model's forecast both exist."""
    result: dict[str, tuple[float | None, int]] = {}
    for name, forecast in forecasts.items():
        both = pd.concat([actual, forecast], axis=1, join="inner").dropna()
        mape = mean_absolute_percentage_error(both.iloc[:, 0], both.iloc[:, 1]) if len(both) else None
        result[name] = (mape, len(both))
    return result


def error_heatmap(actual: pd.Series, forecast: pd.Series) -> pd.DataFrame:
    """MAPE per Zurich weekday (Mon=0) and hour: 168 rows, `mape` NaN where `n` is 0."""
    both = pd.concat([actual.rename("actual"), forecast.rename("forecast")], axis=1, join="inner").dropna()
    local = both.index.tz_convert(ZURICH_TZ)
    cells = {cell: (mean_absolute_percentage_error(rows["actual"], rows["forecast"]), len(rows))
             for cell, rows in both.groupby([local.weekday, local.hour])}
    grid = pd.MultiIndex.from_product([range(7), range(24)], names=["weekday", "hour"])
    scores = [cells.get(cell, (math.nan, 0)) for cell in grid]
    return pd.DataFrame({"weekday": grid.get_level_values(0), "hour": grid.get_level_values(1),
                         "mape": [mape for mape, _ in scores], "n": [hours for _, hours in scores]})


def skipped_hours(target_day: dt.date, present: pd.DatetimeIndex) -> list[pd.Timestamp]:
    """The hours of the Zurich day `target_day` (23, 24 or 25) that `present` lacks."""
    first, last = local_day_bounds(target_day)
    expected = pd.date_range(first, last, freq="h", inclusive="left")
    return list(expected.difference(present))


def _number(value: Any) -> float | None:
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else float(value)


def _run_url(row: pd.Series) -> str:
    return f"{MLFLOW_UI}/#/experiments/{row['experiment_id']}/runs/{row['run_id']}"


def _drift_runs(table: pd.DataFrame) -> pd.DataFrame:
    """The drift_report runs: the ones that logged `drifted_columns`. retrain_monitor runs also log a drift share."""
    if table.empty or "metrics.drifted_columns" not in table:
        return table.iloc[0:0]
    return table[table["metrics.drifted_columns"].notna()]


def _retrain_run(table: pd.DataFrame, drift_run: pd.Series) -> dict | None:
    """The finished champion/challenger run of the drift run's day: the one the monitor started, or the weekly one
    that made it skip. None if retraining did not run that day."""
    if not {"tags.mlflow.runName", "params.reference_date", "status"} <= set(table.columns):
        return None
    runs = table[(table["tags.mlflow.runName"] == RETRAIN_RUN) & (table["status"] == "FINISHED")
                 & (table["params.reference_date"] == drift_run.get("params.reference_date"))]
    if runs.empty:
        return None
    run = runs.sort_values("start_time").iloc[-1]
    return {"run_url": _run_url(run), "promoted": str(run.get("params.promoted")).lower() == "true"}


def _zurich_iso(value: Any) -> str:
    """The API contract wants Zurich offsets; naive store timestamps are UTC."""
    stamp = pd.Timestamp(value)
    stamp = stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp
    return stamp.tz_convert(ZURICH_TZ).isoformat()


def drift_latest(table: pd.DataFrame) -> dict | None:
    """The newest drift run of a `ChampionRepository.runs_table` result, with its per-column scores."""
    runs = _drift_runs(table)
    if runs.empty:
        return None
    row = runs.sort_values("start_time").iloc[-1]
    retrain = str(row.get("params.retrain")).lower() == "true"
    columns = [{"name": column.removeprefix("metrics.score."), "score": _number(row[column]),
                "drifted": bool(row.get(f"metrics.drifted.{column.removeprefix('metrics.score.')}", 0) == 1),
                "method": row.get(f"params.method.{column.removeprefix('metrics.score.')}")}
               for column in table.columns if column.startswith("metrics.score.") and not pd.isna(row[column])]
    return {
        "run_id": row["run_id"], "started_at": _zurich_iso(row["start_time"]),
        "drift_share": float(row["metrics.drift_share"]),
        "threshold_share": _number(row.get("metrics.threshold_share")),
        "drifted_columns": int(row["metrics.drifted_columns"]),
        "retrain": retrain,
        "retrain_run": _retrain_run(table, row) if retrain else None,
        "reference_kind": row.get("params.reference_kind"), "columns": columns,
        "run_url": _run_url(row), "report_url": f"{_run_url(row)}/artifacts",
    }


def drift_history(table: pd.DataFrame) -> list[dict]:
    """One entry per drift run and per monitor run (the one with `model_mape_7d`), oldest first. The fields of the
    other kind of run stay null."""
    if table.empty:
        return []
    drift = table.get("metrics.drifted_columns", pd.Series(np.nan, index=table.index)).notna()
    monitor = table.get("metrics.model_mape_7d", pd.Series(np.nan, index=table.index)).notna()
    history = []
    for _, row in table[drift | monitor].sort_values("start_time").iterrows():
        is_drift = not pd.isna(row.get("metrics.drifted_columns"))
        history.append({
            "run_id": row["run_id"], "started_at": _zurich_iso(row["start_time"]),
            "drift_share": _number(row.get("metrics.drift_share")) if is_drift else None,
            "threshold_share": _number(row.get("metrics.threshold_share")) if is_drift else None,
            "model_mape_7d": None if is_drift else _number(row.get("metrics.model_mape_7d")),
            "baseline_mape_7d": None if is_drift else _number(row.get("metrics.baseline_mape_7d")),
            "run_url": _run_url(row),
        })
    return history
