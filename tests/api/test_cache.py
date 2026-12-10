import dataclasses

from google.api_core.exceptions import ServiceUnavailable


def test_second_identical_call_is_served_from_cache(env):
    env.client.get("/api/overview/series")
    first = dict(env.calls)
    env.client.get("/api/overview/series")
    assert env.calls == first


def test_cache_expires_after_601_seconds(env):
    env.client.get("/api/runs")
    env.clock(599)
    env.client.get("/api/runs")
    assert env.calls["runs"] == 1
    env.clock(2)
    env.client.get("/api/runs")
    assert env.calls["runs"] == 2


def test_what_if_reuses_the_cached_inputs(env):
    env.client.get("/api/forecast")
    env.client.get("/api/forecast", params={"temp_offset": 2})
    env.client.get("/api/forecast", params={"cloud_scale": 50, "holiday": "full"})
    assert env.calls["inputs"] == 1
    env.client.get("/api/overview/weather")  # the weather endpoint shares the entry for the same day
    assert env.calls["inputs"] == 1


def test_an_error_is_not_cached(env):
    env.fail["bigquery"] = ServiceUnavailable("down")
    assert env.client.get("/api/runs").status_code == 503
    del env.fail["bigquery"]
    assert env.client.get("/api/runs").status_code == 200
    assert env.calls["runs"] == 2


def test_registry_is_asked_once_a_minute(env):
    for _ in range(3):
        env.client.get("/api/model")
    assert env.champion.calls["serving_info"] == 1
    env.clock(61)
    env.client.get("/api/model")
    assert env.champion.calls["serving_info"] == 2


def test_model_reloads_only_when_the_version_changes(env):
    env.client.get("/api/forecast")
    env.clock(61)
    env.client.get("/api/forecast", params={"temp_offset": 1})
    assert env.champion.calls["load_model"] == 1  # asked again, same version 3
    env.champion.info = dataclasses.replace(env.champion.info, version="4", model_id="winterload-load-forecast/4")
    env.clock(61)
    body = env.client.get("/api/forecast").json()
    assert env.champion.calls["load_model"] == 2
    assert body["model_id"] == "winterload-load-forecast/4"
