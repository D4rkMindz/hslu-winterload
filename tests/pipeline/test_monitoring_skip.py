import json
import logging
from xml.etree.ElementTree import ParseError

import pandas as pd

from winterload.pipeline import monitoring
from winterload.pipeline.monitoring import publication_probe, skip_check


def test_skip_check_sets_the_kestra_output(monkeypatch, capsys, caplog):
    monkeypatch.setattr(monitoring, "LOG_FORMAT", "kestra")
    with caplog.at_level(logging.WARNING):
        skip_check(logging.getLogger("test"), "DRIFT: skipped, %s row(s)", 3)
    line = capsys.readouterr().out.strip()
    assert line.startswith("::") and line.endswith("::")
    assert json.loads(line[2:-2]) == {"outputs": {"skipped": "DRIFT: skipped, 3 row(s)"}}
    assert "DRIFT: skipped, 3 row(s)" in caplog.text


def test_skip_check_prints_nothing_outside_kestra(monkeypatch, capsys, caplog):
    monkeypatch.setattr(monitoring, "LOG_FORMAT", "text")
    with caplog.at_level(logging.WARNING):
        skip_check(logging.getLogger("test"), "DRIFT: skipped")
    assert capsys.readouterr().out == ""
    assert "DRIFT: skipped" in caplog.text


def test_probe_skips_the_stored_week_when_entsoe_answers_no_xml(monkeypatch, caplog):
    def not_xml(start, end):
        raise ParseError("not well-formed (invalid token): line 1, column 0")

    class Load:
        def __init__(self, storage):
            pass

        def hourly(self, start, end):
            return pd.Series(dtype="float64")

    monkeypatch.setattr(monitoring, "LOG_FORMAT", "text")
    monkeypatch.setattr(publication_probe, "_entsoe_load", not_xml)
    monkeypatch.setattr(publication_probe, "LoadRepository", Load)
    probe = publication_probe.PublicationProbe(logger=logging.getLogger("test"), storage=object(), results=object())
    with caplog.at_level(logging.WARNING):
        probe._log_stored_revision(pd.Timestamp("2026-12-08", tz="UTC"))
    assert "entsoe unavailable for the stored week" in caplog.text
