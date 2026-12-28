import dataclasses
import logging
import threading

import pytest
from google.api_core.exceptions import ServiceUnavailable

from winterload.api.cache import TTLCache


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


class Factory:
    """Returns "v1", "v2", ...; while `gate` is clear it blocks, and `error` makes it raise."""

    def __init__(self) -> None:
        self.calls = 0
        self.error: Exception | None = None
        self.started = threading.Event()
        self.gate = threading.Event()
        self.gate.set()

    def __call__(self) -> str:
        self.calls += 1
        self.started.set()
        assert self.gate.wait(5)
        if self.error:
            raise self.error
        return f"v{self.calls}"


def _stale_cache(max_stale: float = 3600.0):
    """A cache holding "v1" under ("k",), 700 s old with a TTL of 600 s."""
    now = [0.0]
    cache = TTLCache(600.0, lambda: now[0], max_stale=max_stale)
    factory = Factory()
    assert cache.get_or_set(("k",), factory) == "v1"
    now[0] = 700.0
    factory.started.clear()
    return cache, factory, now


def _finish(factory: Factory, before: set[threading.Thread]) -> None:
    """Releases the factory and waits for the refresh threads started since `before`."""
    factory.gate.set()
    for thread in set(threading.enumerate()) - before:
        thread.join(5)
        assert not thread.is_alive()


def test_a_stale_value_comes_back_at_once_and_is_refreshed_once():
    cache, factory, _ = _stale_cache()
    before = set(threading.enumerate())
    factory.gate.clear()
    assert cache.get_or_set(("k",), factory) == "v1"
    assert factory.started.wait(5)
    assert cache.get_or_set(("k",), factory) == "v1"
    _finish(factory, before)
    assert factory.calls == 2
    assert cache.get_or_set(("k",), factory) == "v2"


def test_a_failing_refresh_keeps_the_old_value_and_warns(caplog):
    cache, factory, _ = _stale_cache()
    before = set(threading.enumerate())
    factory.error = ServiceUnavailable("down")
    with caplog.at_level(logging.WARNING):
        assert cache.get_or_set(("k",), factory) == "v1"
        _finish(factory, before)
    assert [r.levelno for r in caplog.records] == [logging.WARNING]
    before = set(threading.enumerate())
    assert cache.get_or_set(("k",), factory) == "v1"
    _finish(factory, before)


def test_beyond_max_stale_the_call_waits_for_the_factory():
    cache, factory, now = _stale_cache()
    now[0] = 3601.0
    assert cache.get_or_set(("k",), factory) == "v2"


def test_without_max_stale_an_expired_entry_is_recomputed_and_an_exception_is_not_cached():
    cache, factory, _ = _stale_cache(max_stale=0.0)
    factory.error = ServiceUnavailable("down")
    with pytest.raises(ServiceUnavailable):
        cache.get_or_set(("k",), factory)
    factory.error = None
    assert cache.get_or_set(("k",), factory) == "v3"
