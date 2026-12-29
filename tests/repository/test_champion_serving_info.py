"""ChampionRepository.serving_info and the training_end tag, against a throwaway SQLite MLflow."""

import datetime as dt

import mlflow
import numpy as np
import pandas as pd
import pytest

from winterload.forecast.features.dataset import TARGET_COLUMN
from winterload.forecast.model.preliminary import PreliminaryModel
from winterload.repository.champion import (
    EVALUATION_ALIAS,
    REGISTERED_MODEL_NAME,
    TRAINING_EXPERIMENT,
    ChampionRepository,
    ModelNotRegistered,
)


@pytest.fixture
def registry(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    yield ChampionRepository(f"sqlite:///{tmp_path}/mlflow.db", git_sha="abc123")
    mlflow.end_run()


@pytest.fixture(scope="module")
def model():
    rng = np.random.default_rng(1)
    frame = pd.DataFrame({"load_lag_48h": rng.uniform(6000, 9000, 200), "load_lag_168h": rng.uniform(6000, 9000, 200)})
    frame[TARGET_COLUMN] = frame["load_lag_48h"]
    return PreliminaryModel().fit(frame)


def test_no_serving_alias_is_not_registered(registry):
    with pytest.raises(ModelNotRegistered):
        registry.serving_info()


def test_the_training_end_tag_is_the_source(registry, model):
    with registry.run("champion_challenger", TRAINING_EXPERIMENT):
        version = registry.replace_serving_model(model, dt.date(2026, 10, 1))
    info = registry.serving_info()
    assert info.version == version and info.model_id == f"{REGISTERED_MODEL_NAME}/{version}"
    assert (info.training_end, info.training_end_source) == (dt.date(2026, 10, 1), "tag")
    assert info.tags["training_end"] == "2026-10-01"


def test_without_the_tag_the_creation_date_is_the_fallback(registry, model):
    with registry.run("champion_challenger", TRAINING_EXPERIMENT):
        registry.replace_serving_model(model)
    info = registry.serving_info()
    assert info.training_end_source == "created_at"
    assert info.training_end == info.created_at.date()
    assert info.holdout_mape is None and info.promoted_at is None


def test_a_kept_champion_shows_its_newest_score_and_its_promotion_date(registry, model):
    promoted_at = dt.datetime(2026, 11, 1, 8, tzinfo=dt.UTC)
    with registry.run("champion_challenger", TRAINING_EXPERIMENT):
        registry.promote(model, model, 0.205, promoted_at, dt.date(2026, 9, 23), dt.date(2026, 10, 15))
        registry.replace_serving_model(model, dt.date(2026, 10, 22), holdout_mape=0.0658)
    info = registry.serving_info()
    assert info.holdout_mape == pytest.approx(0.0658) and info.promoted_at == promoted_at.isoformat()


def test_promote_tags_both_versions_and_serving_info_falls_back_to_the_evaluation_tags(registry, model):
    promoted_at = dt.datetime(2026, 11, 1, 8, tzinfo=dt.UTC)
    with registry.run("champion_challenger", TRAINING_EXPERIMENT):
        registry.promote(model, model, 0.0615, promoted_at, dt.date(2026, 9, 23), dt.date(2026, 10, 15))
    info = registry.serving_info()
    assert (info.training_end, info.training_end_source) == (dt.date(2026, 10, 15), "tag")
    assert info.holdout_mape == pytest.approx(0.0615) and info.promoted_at == promoted_at.isoformat()
    record = registry.load_champion()
    assert record.training_end == dt.date(2026, 9, 23)
    evaluation = registry._client.get_model_version_by_alias(REGISTERED_MODEL_NAME, EVALUATION_ALIAS)
    assert evaluation.tags["training_end"] == "2026-09-23"
