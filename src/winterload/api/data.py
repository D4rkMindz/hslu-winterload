"""The cached reads behind the routes, so two pages (and the story) asking the same thing hit BigQuery once.
Keys are the endpoint-level name plus the validated arguments; a failed read is not cached."""

import datetime as dt

import pandas as pd

from winterload.api.deps import Services
from winterload.api.shape import iso, num
from winterload.forecast.dashboard import mape_by_model, skipped_hours
from winterload.forecast.features.dataset import ZURICH_TZ, local_day_bounds
from winterload.forecast.inference import CHAMPION, MODEL_ROLES, SCHEDULED
from winterload.repository.champion import MONITORING_EXPERIMENT, TRAINING_EXPERIMENT
from winterload.repository.forecast import ForecastRepository
from winterload.repository.load import LoadRepository
from winterload.repository.training_frame import load_inference_frame

DAY = dt.timedelta(days=1)


def actual(s: Services, start: dt.date, end: dt.date) -> pd.Series:
    """Load per UTC hour in `[start, end)`."""
    return s.cache.get_or_set(("actual", start, end), lambda: LoadRepository(s.storage).hourly(start, end))


def scheduled(s: Services, role: str, start: dt.date, end: dt.date) -> pd.Series:
    return s.cache.get_or_set(("scheduled", role, start, end),
                              lambda: ForecastRepository(s.storage).scheduled(start, end, role))


def rows(s: Services, start: dt.date, end: dt.date) -> pd.DataFrame:
    return s.cache.get_or_set(("rows", start, end), lambda: ForecastRepository(s.storage).rows(start, end))


def runs(s: Services, start: dt.date, end: dt.date) -> pd.DataFrame:
    return s.cache.get_or_set(("runs", start, end), lambda: ForecastRepository(s.storage).runs(start, end))


def inputs(s: Services, day: dt.date) -> pd.DataFrame:
    """The model inputs of `day`; shared by the weather and the forecast endpoints, never mutated."""
    return s.cache.get_or_set(("inputs", day), lambda: load_inference_frame(s.storage, day))


def drift_table(s: Services, days: int) -> pd.DataFrame:
    since = pd.Timestamp(s.today() - days * DAY, tz=ZURICH_TZ).to_pydatetime()
    # The training experiment holds the champion/challenger runs that show whether a drift retrain ran.
    experiments = [MONITORING_EXPERIMENT, TRAINING_EXPERIMENT]
    return s.cache.get_or_set(("drift", days), lambda: s.champion.runs_table(experiments, since))


def local_hours(start: dt.date, end: dt.date) -> pd.DatetimeIndex:
    """Every UTC hour of the Zurich days `start..end` (inclusive)."""
    first, last = local_day_bounds(start)[0], local_day_bounds(end)[1]
    return pd.date_range(first.tz_convert("UTC"), last.tz_convert("UTC"), freq="h", inclusive="left")


def model_ids(s: Services, start: dt.date, end: dt.date) -> dict[str, str | None]:
    """The model id of the newest forecast row per role."""
    table = rows(s, start, end)
    ids: dict[str, str | None] = dict.fromkeys(MODEL_ROLES)
    if not table.empty:
        for role, group in table.sort_values("started_at").groupby("model_role"):
            ids[str(role)] = str(group["model_id"].iloc[-1])
    return ids


def kpis(s: Services) -> dict:
    today = s.today()
    start, end = today - 7 * DAY, today - DAY
    return s.cache.get_or_set(("kpis", today), lambda: _kpis(s, today, start, end))


def _kpis(s: Services, today: dt.date, start: dt.date, end: dt.date) -> dict:
    load = actual(s, start - DAY, today + DAY)
    newest = load.last_valid_index()
    window = local_hours(start, end)
    forecasts = {role: scheduled(s, role, start - DAY, today + DAY).reindex(window) for role in MODEL_ROLES}
    mape = mape_by_model(load.reindex(window), forecasts)
    ids = model_ids(s, today - DAY, today + 2 * DAY)
    run_table = runs(s, start, today + 2 * DAY)
    last_run = None
    if not run_table.empty:
        run = run_table.iloc[-1]
        target = pd.Timestamp(run["target_day"]).date()
        written = rows(s, target - DAY, target + 2 * DAY)
        mine = written.loc[written["run_id"] == run["id"]]
        # A scheduled run owes the champion every hour; a manual run may ask for one role only.
        if run["run_type"] == SCHEDULED:
            mine = mine.loc[mine["model_role"] == CHAMPION]
        present = pd.DatetimeIndex(mine["prediction_time"].unique())
        last_run = {
            "id": run["id"], "started_at": iso(run["started_at"]), "completed_at": iso(run["completed_at"]),
            "target_day": target.isoformat(), "run_type": run["run_type"],
            "rows_written": int(sum(run[f"rows_{role}"] for role in MODEL_ROLES)),
            "skipped_hours": [iso(hour) for hour in skipped_hours(target, present)],
        }
    return {
        "window": {"start": start.isoformat(), "end": end.isoformat()},
        "mape_7d": {**{role: num(mape[role][0]) for role in MODEL_ROLES}, "hours": mape["champion"][1]},
        "freshness": {"newest_load_hour": iso(newest) if newest is not None else None,
                      "champion_model_id": ids["champion"], "last_run": last_run,
                      "newest_mw": num(load.loc[newest]) if newest is not None else None},
    }
