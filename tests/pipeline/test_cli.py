import logging

from winterload import pipeline
from winterload.config import settings


def test_main_logs_the_git_sha_and_the_selected_stage(monkeypatch, caplog):
    ran = []
    monkeypatch.setattr("sys.argv", ["winterload", "-p", "monitoring"])
    monkeypatch.setattr(settings, "git_sha", "abc123")
    monkeypatch.setattr(pipeline.MonitoringPipeline, "run_all", lambda: ran.append("monitoring"))
    with caplog.at_level(logging.INFO, logger="winterload.pipeline"):
        pipeline.main()
    assert "winterload abc123 runs monitoring" in caplog.text
    assert ran == ["monitoring"]
