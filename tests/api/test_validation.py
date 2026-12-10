import datetime as dt

import pytest

TOMORROW = dt.date(2026, 12, 10)


def get(env, path, **params):
    return env.client.get(path, params=params).status_code


@pytest.mark.parametrize("path", ["/api/overview/series", "/api/overview/heatmap", "/api/runs"])
def test_range_bounds(env, path):
    assert get(env, path, start="2026-09-22") == 422  # before the first day after the test year
    assert get(env, path, start="2026-09-23", end="2026-09-23") == 200
    assert get(env, path, end="2026-12-11") == 422  # after tomorrow
    assert get(env, path, start="2026-12-05", end="2026-12-04") == 422
    assert get(env, path, start="nonsense") == 422
    assert get(env, path, end="2026-13-40") == 422


@pytest.mark.parametrize("path", ["/api/overview/series", "/api/overview/heatmap", "/api/runs"])
def test_range_of_92_days_passes_and_93_fails(env, path):
    env.set_now(dt.datetime(2027, 1, 1, 10, tzinfo=dt.UTC))  # tomorrow = 2027-01-02
    assert get(env, path, start="2026-10-03", end="2027-01-02") == 200
    assert get(env, path, start="2026-10-02", end="2027-01-02") == 422


def test_weather_day_bounds(env):
    path = "/api/overview/weather"
    assert get(env, path, day="2026-09-22") == 422
    assert get(env, path, day="2026-09-23") == 200
    assert get(env, path, day="2026-12-11") == 422


def test_forecast_day_guard(env):
    assert get(env, "/api/forecast", day="2026-09-23") == 422  # its Zurich day starts inside the test year
    assert get(env, "/api/forecast", day="2026-09-24") == 200
    assert get(env, "/api/forecast", day="2026-12-10") == 200
    assert get(env, "/api/forecast", day="2026-12-11") == 422
    assert get(env, "/api/forecast", day="garbage") == 422


@pytest.mark.parametrize(("name", "value", "status"), [
    ("temp_offset", -10.5, 422), ("temp_offset", 10.5, 422), ("temp_offset", 0.25, 422),
    ("temp_offset", -10, 200), ("temp_offset", 10, 200), ("temp_offset", 0.5, 200),
    ("cloud_scale", -1, 422), ("cloud_scale", 201, 422), ("cloud_scale", 0, 200), ("cloud_scale", 200, 200),
    ("radiation_scale", -1, 422), ("radiation_scale", 201, 422),
    ("holiday", "sometimes", 422), ("holiday", "none", 200), ("holiday", "full", 200),
    ("contributions", "maybe", 422),
])
def test_what_if_bounds(env, name, value, status):
    assert get(env, "/api/forecast", **{name: value}) == status


def test_errors_are_pydantic_shaped(env):
    body = env.client.get("/api/forecast", params={"day": "2026-09-23"}).json()
    assert isinstance(body["detail"], list) and "msg" in body["detail"][0]
