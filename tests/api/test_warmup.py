import logging
import threading

from fastapi.testclient import TestClient

from winterload.api import warmup
from winterload.api.app import app

PAGES = ["/api/story", "/api/model", "/api/overview/kpis"]


def test_warm_fills_the_cache_for_the_pages(env):
    warmup.warm(env.services)
    calls, champion_calls = dict(env.calls), dict(env.champion.calls)
    for path in PAGES:
        assert env.client.get(path).status_code == 200
    assert env.calls == calls
    assert env.champion.calls == champion_calls


def test_a_failing_part_warns_and_the_others_are_still_warmed(env, monkeypatch, caplog):
    def broken(services):
        raise RuntimeError("boom")

    monkeypatch.setattr(warmup, "story", broken)
    with caplog.at_level(logging.WARNING):
        warmup.warm(env.services)
    assert "Warming story failed" in caplog.text
    calls = dict(env.calls)
    for path in ("/api/model", "/api/overview/kpis", "/api/runs", "/api/forecast"):
        assert env.client.get(path).status_code == 200
    assert env.calls == calls


def test_without_warmup_the_app_starts_no_warmup_thread(monkeypatch):
    monkeypatch.delenv("WARMUP", raising=False)
    with TestClient(app):
        assert "warmup" not in [thread.name for thread in threading.enumerate()]
