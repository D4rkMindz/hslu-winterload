"""The comparison stage with a fake registry and synthetic frames: what gets registered, and what the data gate
stops."""

import contextlib
import datetime as dt
import logging
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from winterload.forecast.features.dataset import TARGET_COLUMN
from winterload.pipeline.training import champion_challenger
from winterload.repository.champion import DATA_GATE_TAG

REFERENCE_DATE = dt.date(2026, 12, 28)
REGISTERING = {"promote", "replace_serving_model", "register_challenger", "point_challenger_at"}


class FakeStorage:
    def read_marker(self, key):
        return None


class FakeRegistry:
    def __init__(self, champion=None):
        self.champion = champion
        self.calls = []

    def finished_run_since(self, name, experiment, since):
        return None

    def load_champion(self):
        return self.champion

    def run(self, name, experiment):
        return contextlib.nullcontext()

    def __getattr__(self, name):
        def record(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            return "7"

        return record

    def names(self):
        return [name for name, _, _ in self.calls]

    def call(self, wanted):
        [found] = [(args, kwargs) for name, args, kwargs in self.calls if name == wanted]
        return found


class FixedModel:
    """Stands for a champion, or its refit, with a known score."""

    def __init__(self, score, refit=None):
        self.score = score
        self.refit = refit

    def evaluate(self, data):
        return self.score

    def unfitted_copy(self):
        return self.refit

    def fit(self, train):
        return self


def _champion(score, refit=None):
    return SimpleNamespace(evaluation_model=FixedModel(score, refit))


def _load_dataframe(storage, start, end):
    # Only the newest 30 days of each window, so LightGBM fits fast.
    hours = pd.date_range(max(start, end - dt.timedelta(days=30)), end, freq="h", tz="UTC", inclusive="left")
    rng = np.random.default_rng(start.toordinal())
    frame = pd.DataFrame({
        "event_timestamp": hours,
        "load_lag_48h": rng.uniform(6000, 9000, size=len(hours)),
        "load_lag_168h": rng.uniform(6000, 9000, size=len(hours)),
    })
    frame[TARGET_COLUMN] = frame["load_lag_48h"] + rng.normal(0, 50, size=len(hours))
    return frame


@pytest.fixture
def stage(monkeypatch):
    """Runs the stage against `registry`; `missing_day` is a day whose load was rejected."""

    def run(registry, missing_day=None):
        class FakeLoad:
            def __init__(self, storage):
                pass

            def hourly(self, start, end):
                hours = pd.date_range(start, end, freq="h", tz="UTC", inclusive="left")
                load = pd.Series(7000.0, index=hours)
                if missing_day:
                    load[load.index.date == missing_day] = np.nan
                return load

        monkeypatch.setattr(champion_challenger, "load_dataframe", _load_dataframe)
        monkeypatch.setattr(champion_challenger, "champion_repository", lambda: registry)
        monkeypatch.setattr(champion_challenger, "LoadRepository", FakeLoad)
        champion_challenger.ChampionChallengerPipeline(storage=FakeStorage()).run(REFERENCE_DATE)
        return registry

    return run


def test_a_clean_week_promotes_the_better_challenger(stage):
    registry = stage(FakeRegistry(_champion(0.5)))

    assert "promote" in registry.names()
    assert "replace_serving_model" not in registry.names()
    _, logged = registry.call("log")
    assert {"baseline_mape", "refit_in_sample_mape"} <= set(logged["metrics"])
    assert logged["params"]["promoted"] is True
    assert registry.call("tag")[0] == ({DATA_GATE_TAG: "passed"},)


def test_a_clean_week_keeps_the_champion_and_registers_the_challenger(stage):
    refit = FixedModel(0.00005)
    registry = stage(FakeRegistry(_champion(0.0001, refit)))

    assert "promote" not in registry.names()
    args, tags = registry.call("replace_serving_model")
    assert args == (refit,) and tags["holdout_mape"] == 0.0001
    assert "register_challenger" in registry.names()


@pytest.mark.parametrize("champion", [_champion(0.5), _champion(0.0001, FixedModel(0.00005))],
                         ids=["better challenger", "worse challenger"])
def test_a_rejected_day_moves_no_model(stage, caplog, champion):
    with caplog.at_level(logging.WARNING):
        registry = stage(FakeRegistry(champion), missing_day=dt.date(2026, 12, 24))

    assert not REGISTERING & set(registry.names())
    assert registry.call("tag")[0] == ({DATA_GATE_TAG: "blocked"},)
    assert registry.call("log")[1]["params"]["promoted"] is False
    assert registry.call("log_training_data")[0][1] == "serving_train"
    assert any(record.levelno == logging.WARNING and "2026-12-24" in record.getMessage()
               for record in caplog.records)


def test_without_a_champion_a_rejected_day_registers_nothing(stage):
    registry = stage(FakeRegistry(), missing_day=dt.date(2026, 12, 24))

    assert not REGISTERING & set(registry.names())
    assert registry.call("tag")[0] == ({DATA_GATE_TAG: "blocked"},)
