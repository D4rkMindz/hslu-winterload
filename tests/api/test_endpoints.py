import datetime as dt

import pandas as pd
import pytest
from mlflow.exceptions import MlflowException

from winterload.api import data
from winterload.repository.champion import TrackingUnavailable

TODAY, TOMORROW = dt.date(2026, 12, 9), dt.date(2026, 12, 10)
# Every endpoint with the source it depends on.
BIGQUERY = ["/api/overview/series", "/api/overview/kpis", "/api/overview/weather", "/api/overview/heatmap",
            "/api/runs"]


def test_healthz(env):
    assert env.client.get("/healthz").json() == {"status": "ok"}


def test_series_shape(env):
    body = env.client.get("/api/overview/series").json()
    assert body["start"] == "2026-12-03" and body["end"] == "2026-12-10"
    assert [m["role"] for m in body["models"]] == ["champion", "challenger", "baseline"]
    assert body["models"][0]["model_id"] == "winterload-load-forecast/3"
    assert len(body["points"]) == 8 * 24
    first, last = body["points"][0], body["points"][-1]
    assert first["time"] == "2026-12-03T00:00:00+01:00"
    assert set(first) == {"time", "actual", "champion", "challenger", "baseline"}
    assert first["actual"] is not None and last["actual"] is None  # tomorrow has no actual


def test_kpis_shape(env):
    body = env.client.get("/api/overview/kpis").json()
    assert body["window"] == {"start": "2026-12-02", "end": "2026-12-08"}
    assert body["mape_7d"]["hours"] == 7 * 24
    assert body["mape_7d"]["champion"] == pytest.approx(0.02)
    assert body["mape_7d"]["baseline"] == pytest.approx(0.1)
    fresh = body["freshness"]
    assert fresh["champion_model_id"] == "winterload-load-forecast/3"
    assert fresh["newest_load_hour"] == "2026-12-09T10:00:00+01:00"
    run = fresh["last_run"]
    assert run["id"] == "r2" and run["target_day"] == "2026-12-10" and run["rows_written"] == 66
    assert run["skipped_hours"] == ["2026-12-10T22:00:00+01:00", "2026-12-10T23:00:00+01:00"]


def test_weather_shape(env):
    body = env.client.get("/api/overview/weather").json()
    assert body["day"] == "2026-12-10" and len(body["points"]) == 24
    assert set(body["points"][1]) == {"time", "temperature_2m", "cloud_cover", "shortwave_radiation"}
    assert body["points"][0]["temperature_2m"] is None


def test_heatmap_shape(env):
    body = env.client.get("/api/overview/heatmap", params={"role": "baseline"}).json()
    assert body["role"] == "baseline" and len(body["cells"]) == 168
    cell = next(c for c in body["cells"] if c["n"])
    assert set(cell) == {"weekday", "hour", "mape", "n"} and cell["mape"] == pytest.approx(0.1)


def test_forecast_shape(env):
    body = env.client.get("/api/forecast").json()
    assert body["day"] == "2026-12-10" and body["model_id"] == "winterload-load-forecast/3"
    assert body["what_if"] == {"temp_offset": 0.0, "cloud_scale": 100.0, "radiation_scale": 100.0,
                               "holiday": "stored"}
    assert len(body["hours"]) == 24 and isinstance(body["expected_value"], float)
    hour = body["hours"][5]
    assert set(hour) == {"time", "skipped", "missing", "actual", "champion", "baseline", "inputs", "contributions"}
    assert {"temperature_2m", "holiday_share_ch", "hour", "load_lag_168h"} <= set(hour["inputs"])


def test_model_shape(env):
    body = env.client.get("/api/model").json()
    assert body["registered_model"] == "winterload-load-forecast" and body["alias"] == "champion"
    assert body["version"] == "3" and body["created_at"] == "2026-11-02T10:00:00+01:00"
    assert body["tags"] == {"holdout_mape": 0.0615, "promoted_at": "2026-11-01T08:00:00+00:00",
                            "training_end": "2026-11-01", "training_end_source": "tag"}
    assert body["links"]["mlflow"] == "https://mlflow.darker.dev"
    assert body["links"]["model"].endswith("/versions/3")


def test_drift_shape(env):
    body = env.client.get("/api/drift", params={"days": 30}).json()
    latest = body["latest"]
    assert latest["run_id"] == "d2" and latest["drift_share"] == 0.25 and latest["retrain"] is False
    assert latest["retrain_run"] is None
    assert latest["columns"] == [{"name": "temperature_2m", "score": 0.12, "drifted": True, "method": "wasserstein"}]
    assert latest["run_url"] == "https://mlflow.darker.dev/#/experiments/7/runs/d2"
    assert [h["run_id"] for h in body["history"]] == ["d1", "d2", "m1"]
    assert env.client.get("/api/drift", params={"days": 0}).status_code == 422
    assert env.client.get("/api/drift", params={"days": 366}).status_code == 422


def test_runs_shape_newest_first_and_filter(env):
    runs = env.client.get("/api/runs").json()["runs"]
    assert [r["id"] for r in runs] == ["r2", "r1"]
    assert runs[0]["rows_written"] == {"champion": 22, "challenger": 22, "baseline": 22}
    assert runs[0]["skipped_hours"] == 2 and runs[1]["skipped_hours"] == 0
    assert runs[0]["kestra_execution_id"] == "k-1" and runs[1]["kestra_execution_id"] is None
    only = env.client.get("/api/runs", params={"run_type": "manual"}).json()["runs"]
    assert [r["id"] for r in only] == ["r1"]
    assert env.client.get("/api/runs", params={"run_type": "x"}).status_code == 422


@pytest.mark.parametrize(("run_type", "skipped"), [("scheduled", 24), ("manual", 0)])
def test_only_a_scheduled_run_owes_the_champion_every_hour(env, monkeypatch, run_type, skipped):
    stamps = pd.date_range("2026-12-09 23:00", periods=24, freq="h", tz="UTC")  # the local day TOMORROW
    written = pd.DataFrame({"prediction_time": stamps, "model_role": "baseline", "model_id": "seasonal_naive_168h",
                            "result": 1.0, "run_id": "r3", "started_at": pd.Timestamp("2026-12-09 07:00", tz="UTC"),
                            "run_type": run_type})
    run = pd.DataFrame([{"id": "r3", "started_at": pd.Timestamp("2026-12-09 07:00", tz="UTC"),
                         "completed_at": pd.Timestamp("2026-12-09 07:01", tz="UTC"), "target_day": TOMORROW,
                         "run_type": run_type, "kestra_execution_id": None,
                         "rows_champion": 0, "rows_challenger": 0, "rows_baseline": 24}])
    monkeypatch.setattr(data.ForecastRepository, "rows", lambda self, start, end: written)
    monkeypatch.setattr(data.ForecastRepository, "runs", lambda self, start, end: run)
    assert env.client.get("/api/runs").json()["runs"][0]["skipped_hours"] == skipped
    last_run = env.client.get("/api/overview/kpis").json()["freshness"]["last_run"]
    assert last_run["id"] == "r3" and len(last_run["skipped_hours"]) == skipped


def test_story_shape(env):
    body = env.client.get("/api/story").json()
    assert body["unavailable"] == []
    assert body["model"]["model_id"] == "winterload-load-forecast/3"
    assert body["mape_7d"]["champion"] == pytest.approx(0.02)
    assert body["drift"]["drift_share"] == 0.25 and body["forecast_runs_30d"] == 2
    assert body["load"]["newest_mw"] > 0


@pytest.mark.parametrize("path", BIGQUERY + ["/api/forecast"])
def test_bigquery_down_is_503(env, path):
    from google.api_core.exceptions import ServiceUnavailable
    env.fail["bigquery"] = ServiceUnavailable("secret host")
    response = env.client.get(path)
    assert response.status_code == 503
    assert response.json() == {"error": "BigQuery is unavailable.", "source": "bigquery"}


@pytest.mark.parametrize("path", ["/api/model", "/api/drift", "/api/forecast"])
def test_mlflow_down_is_503(env, path):
    env.champion.serving_info = lambda: (_ for _ in ()).throw(TrackingUnavailable("secret"))
    env.champion.runs_table = lambda *a: (_ for _ in ()).throw(MlflowException("secret"))
    response = env.client.get(path)
    assert response.status_code == 503
    assert response.json() == {"error": "MLflow is unavailable.", "source": "mlflow"}


def test_story_is_partial_when_mlflow_is_down(env):
    env.champion.serving_info = lambda: (_ for _ in ()).throw(TrackingUnavailable("x"))
    env.champion.runs_table = lambda *a: (_ for _ in ()).throw(TrackingUnavailable("x"))
    body = env.client.get("/api/story")
    assert body.status_code == 200
    assert body.json()["unavailable"] == ["mlflow"] and body.json()["model"] is None
    assert body.json()["load"] is not None


def test_story_is_503_when_everything_is_down(env):
    from google.api_core.exceptions import ServiceUnavailable
    env.fail["bigquery"] = ServiceUnavailable("x")
    env.champion.serving_info = lambda: (_ for _ in ()).throw(TrackingUnavailable("x"))
    env.champion.runs_table = lambda *a: (_ for _ in ()).throw(TrackingUnavailable("x"))
    assert env.client.get("/api/story").status_code == 503
