import datetime as dt
import logging

import pytest
import requests

from winterload.config import settings
from winterload.pipeline import monitoring
from winterload.pipeline.monitoring.image_check import ImageCheckPipeline
from winterload.pipeline.monitoring.retrain_monitor import RetrainMonitorPipeline

IMAGE_SHA = "image111"


@pytest.fixture(autouse=True)
def kestra_image(monkeypatch):
    monkeypatch.setattr(settings, "git_sha", IMAGE_SHA)
    monkeypatch.setattr(monitoring, "LOG_FORMAT", "kestra")


def _github_answers(monkeypatch, payload=None, error=None):
    calls = []

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return payload

    def fake_get(url, **kwargs):
        calls.append(url)
        if error:
            raise error
        return FakeResponse()

    monkeypatch.setattr("winterload.source.github.requests.get", fake_get)
    return calls


def _missing(age):
    date = (dt.datetime.now(dt.UTC) - age).isoformat()
    return {"commits": [{"sha": "missing222", "commit": {"committer": {"date": date}}}]}


def _run(caplog):
    with caplog.at_level(logging.INFO):
        ImageCheckPipeline(logger=logging.getLogger("t"), storage=object()).run()
    return [record.getMessage() for record in caplog.records if record.levelno >= logging.WARNING]


def test_a_stale_image_warns_with_both_shas_and_sets_the_skipped_output(monkeypatch, capsys, caplog):
    _github_answers(monkeypatch, _missing(dt.timedelta(days=3)))
    warning, = _run(caplog)
    assert IMAGE_SHA in warning and "missing222" in warning
    assert '"skipped"' in capsys.readouterr().out


def test_an_image_lacking_only_a_fresh_commit_does_not_warn(monkeypatch, capsys, caplog):
    _github_answers(monkeypatch, _missing(dt.timedelta(hours=1)))
    assert _run(caplog) == []
    assert capsys.readouterr().out == ""


def test_a_local_image_makes_no_request(monkeypatch, caplog):
    monkeypatch.setattr(settings, "git_sha", "local")
    calls = _github_answers(monkeypatch)
    assert _run(caplog) == []
    assert calls == []


@pytest.mark.parametrize("answer", [
    {"error": requests.ConnectionError("no route")},
    {"payload": {"message": "Not Found"}},
    {"payload": {"commits": [{"sha": "missing222"}]}},
])
def test_an_unusable_answer_warns_and_does_not_raise(monkeypatch, caplog, answer):
    _github_answers(monkeypatch, **answer)
    warning, = _run(caplog)
    assert "could not ask GitHub" in warning


def test_runs_before_the_retrain_monitor():
    assert ImageCheckPipeline.order < RetrainMonitorPipeline.order
