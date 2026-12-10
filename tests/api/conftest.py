"""The API against fakes: repositories replaced in winterload.api.data, a fake champion registry with a tiny real
LightGBM model, and an injected clock. No BigQuery, no MLflow."""

import datetime as dt
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from winterload.api import data
from winterload.api.app import app
from winterload.api.cache import TTLCache
from winterload.api.deps import Services, get_services
from winterload.forecast.features.dataset import (
    LAG_COLUMNS,
    TARGET_COLUMN,
    WEATHER_COLUMNS,
    _calendar_features,
    assemble_inference_frame,
)
from winterload.forecast.model.preliminary import PreliminaryModel
from winterload.repository.champion import ServingInfo

NOW = dt.datetime(2026, 12, 9, 10, tzinfo=dt.UTC)  # today in Zurich: 2026-12-09, tomorrow 2026-12-10
TODAY = dt.date(2026, 12, 9)
TOMORROW = dt.date(2026, 12, 10)


def hours(start: dt.date, end: dt.date) -> pd.DatetimeIndex:
    return pd.date_range(pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC"), freq="h", inclusive="left")


def synthetic_load(index: pd.DatetimeIndex) -> pd.Series:
    local = index.tz_convert("Europe/Zurich")
    return pd.Series(7000 + 10 * local.hour + 100 * local.dayofweek, index=index, dtype="float64")


@pytest.fixture(scope="session")
def tiny_model() -> PreliminaryModel:
    """Fitted on 200 synthetic rows with the real feature column names."""
    rng = np.random.default_rng(0)
    stamps = pd.Series(pd.date_range("2026-01-01", periods=200, freq="h", tz="UTC"))
    train = _calendar_features(stamps)
    for column in (*WEATHER_COLUMNS, *LAG_COLUMNS):
        train[column] = rng.uniform(0, 100, size=200)
    train[TARGET_COLUMN] = 7000 + 5 * train["temperature_2m"] + train["load_lag_168h"] + 10 * train["hour"]
    return PreliminaryModel().fit(train)


def info(version: str = "3", training_end: dt.date | None = dt.date(2026, 11, 1), source: str | None = "tag"):
    return ServingInfo(version=version, model_id=f"winterload-load-forecast/{version}",
                       created_at=dt.datetime(2026, 11, 2, 9, tzinfo=dt.UTC), tags={}, training_end=training_end,
                       training_end_source=source, holdout_mape=0.0615, promoted_at="2026-11-01T08:00:00+00:00")


def drift_table() -> pd.DataFrame:
    base = {"experiment_id": "7", "metrics.drifted_columns": np.nan, "metrics.drift_share": np.nan,
            "metrics.threshold_share": np.nan, "metrics.score.temperature_2m": np.nan,
            "metrics.drifted.temperature_2m": np.nan, "params.method.temperature_2m": None, "params.retrain": None,
            "params.reference_kind": None, "metrics.model_mape_7d": np.nan, "metrics.baseline_mape_7d": np.nan}
    old = base | {"run_id": "d1", "start_time": pd.Timestamp("2026-12-01 05:00", tz="UTC"),
                  "metrics.drifted_columns": 0.0, "metrics.drift_share": 0.0, "metrics.threshold_share": 0.5}
    new = base | {"run_id": "d2", "start_time": pd.Timestamp("2026-12-08 05:00", tz="UTC"),
                  "metrics.drifted_columns": 1.0, "metrics.drift_share": 0.25, "metrics.threshold_share": 0.5,
                  "metrics.score.temperature_2m": 0.12, "metrics.drifted.temperature_2m": 1.0,
                  "params.method.temperature_2m": "wasserstein", "params.retrain": "False",
                  "params.reference_kind": "training"}
    monitor = base | {"run_id": "m1", "start_time": pd.Timestamp("2026-12-08 06:00", tz="UTC"),
                      "metrics.model_mape_7d": 0.05, "metrics.baseline_mape_7d": 0.08}
    return pd.DataFrame([old, new, monitor])


class FakeChampion:
    def __init__(self, model: PreliminaryModel) -> None:
        self.model = model
        self.info = info()
        self.calls = {"serving_info": 0, "load_model": 0, "runs_table": 0}

    def serving_info(self) -> ServingInfo:
        self.calls["serving_info"] += 1
        return self.info

    def load_model(self, alias: str):
        self.calls["load_model"] += 1
        return self.model, self.info.model_id

    def runs_table(self, experiments, since):
        self.calls["runs_table"] += 1
        return drift_table()


@pytest.fixture
def env(monkeypatch, tiny_model):
    """`env.client`, `env.clock(seconds)`, `env.champion`, `env.calls` (repository hit counters) and
    `env.fail[source]` to make a source raise."""
    state = {"mono": 0.0, "now": NOW}
    calls = {"actual": 0, "scheduled": 0, "rows": 0, "runs": 0, "inputs": 0}
    fail: dict[str, Exception] = {}
    champion = FakeChampion(tiny_model)

    def check(source: str, name: str) -> None:
        calls[name] += 1
        if source in fail:
            raise fail[source]

    class FakeLoad:
        def __init__(self, storage): ...

        def hourly(self, start, end):
            check("bigquery", "actual")
            series = synthetic_load(hours(start, end))
            return series.where(series.index < pd.Timestamp(NOW).floor("h"))

    class FakeForecasts:
        def __init__(self, storage): ...

        def scheduled(self, start, end, role):
            check("bigquery", "scheduled")
            factor = {"champion": 1.02, "challenger": 1.03, "baseline": 1.1}[role]
            index = hours(start, min(end, TOMORROW + dt.timedelta(days=1)))
            return (synthetic_load(index) * factor).rename("result")

        def rows(self, start, end):
            check("bigquery", "rows")
            stamps = pd.date_range("2026-12-09 23:00", periods=22, freq="h", tz="UTC")  # last 2 local hours missing
            ids = {"champion": "winterload-load-forecast/3", "challenger": "winterload-load-forecast/4",
                   "baseline": "seasonal_naive_168h"}
            frames = [pd.DataFrame({"prediction_time": stamps, "model_role": role, "model_id": model_id,
                                    "result": 1.0, "run_id": "r2", "started_at": pd.Timestamp(NOW),
                                    "run_type": "scheduled"}) for role, model_id in ids.items()]
            return pd.concat(frames, ignore_index=True)

        def runs(self, start, end):
            check("bigquery", "runs")
            return pd.DataFrame([
                {"id": "r1", "started_at": pd.Timestamp("2026-12-08 06:00", tz="UTC"),
                 "completed_at": pd.Timestamp("2026-12-08 06:01", tz="UTC"), "target_day": dt.date(2026, 12, 9),
                 "run_type": "manual", "kestra_execution_id": None,
                 "rows_champion": 24, "rows_challenger": 24, "rows_baseline": 24},
                {"id": "r2", "started_at": pd.Timestamp("2026-12-09 06:00", tz="UTC"),
                 "completed_at": pd.Timestamp("2026-12-09 06:01", tz="UTC"), "target_day": TOMORROW,
                 "run_type": "scheduled", "kestra_execution_id": "k-1",
                 "rows_champion": 22, "rows_challenger": 22, "rows_baseline": 22}])

    def fake_inputs(storage, day):
        check("bigquery", "inputs")
        index = hours(day - dt.timedelta(days=8), day + dt.timedelta(days=1))
        load = synthetic_load(index)
        weather = pd.DataFrame({"event_timestamp": index, "temperature_2m": 5.0 + np.arange(len(index)) % 7,
                                "cloud_cover": 60.0, "shortwave_radiation": 100.0})
        frame = assemble_inference_frame(load, weather, day)
        frame.loc[frame.index[0], "temperature_2m"] = np.nan  # one hour with a missing input
        return frame

    monkeypatch.setattr(data, "LoadRepository", FakeLoad)
    monkeypatch.setattr(data, "ForecastRepository", FakeForecasts)
    monkeypatch.setattr(data, "load_inference_frame", fake_inputs)

    def clock() -> float:
        return state["mono"]

    services = Services(storage=object(), champion=champion, now=lambda: state["now"],
                        cache=TTLCache(600.0, clock), _serving=TTLCache(60.0, clock))
    app.dependency_overrides[get_services] = lambda: services
    yield SimpleNamespace(client=TestClient(app, raise_server_exceptions=False), champion=champion, calls=calls,
                          fail=fail, services=services, clock=lambda s: state.update(mono=state["mono"] + s),
                          set_now=lambda now: state.update(now=now))
    app.dependency_overrides.clear()

