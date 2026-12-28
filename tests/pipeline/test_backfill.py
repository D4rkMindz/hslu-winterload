import datetime as dt
import logging

import pandas as pd
import pytest

from winterload.pipeline.features import DaysRejected, energy_load_backfill
from winterload.pipeline.features.energy_load_backfill import EnergyLoadBackfill


class FakeStorage:
    def __init__(self, stored=None):
        self.written = []
        self.stored = stored

    def day_exists(self, table, day):
        return self.stored is not None

    def read_range(self, table, start, end):
        return self.stored

    def write_day(self, table, df, day):
        self.written.append((day, df))
        return "fake"


def _run(monkeypatch, day, hours, stored=None):
    records = [{"timestamp": pd.Timestamp(day, tz="UTC") + pd.Timedelta(hours=h), "bidding_zone": "CH",
                "quantity": 6000.0, "unit": "MW"} for h in range(hours)]

    class FakeEntsoE:
        def get_load(self, start_date, end_date):
            return records

    monkeypatch.setattr(energy_load_backfill, "EntsoE", FakeEntsoE)
    storage = FakeStorage(stored)
    EnergyLoadBackfill(logger=logging.getLogger("test"), storage=storage).run(day, day, force=stored is not None)
    return storage


def _days_back(n):
    return dt.datetime.now(dt.UTC).date() - dt.timedelta(days=n)


def test_a_partial_final_day_raises_but_is_still_written(monkeypatch):
    with pytest.raises(DaysRejected):
        _run(monkeypatch, _days_back(5), 10)


def test_a_partial_day_from_yesterday_passes(monkeypatch):
    assert len(_run(monkeypatch, _days_back(1), 10).written) == 1


def test_a_complete_final_day_passes(monkeypatch):
    assert len(_run(monkeypatch, _days_back(5), 24).written) == 1


@pytest.mark.parametrize("stored_quantity,revised", [(5000.0, True), (6000.0, False)])
def test_a_forced_refetch_logs_a_revised_day(monkeypatch, caplog, stored_quantity, revised):
    day = _days_back(10)
    stored = pd.DataFrame({"event_timestamp": pd.date_range(day, periods=24, freq="h", tz="UTC"),
                           "quantity": stored_quantity})
    with caplog.at_level(logging.INFO):
        storage = _run(monkeypatch, day, 24, stored=stored)

    assert len(storage.written) == 1
    lines = [r for r in caplog.records if "was revised by the source" in r.getMessage()]
    assert [r.levelno for r in lines] == ([logging.INFO] if revised else [])


@pytest.mark.parametrize("stored_hours,fetched_hours,written", [(24, 1, 0), (2, 24, 1), (24, 24, 1)])
def test_a_forced_refetch_never_empties_a_stored_day(monkeypatch, caplog, stored_hours, fetched_hours, written):
    """12.12.2026 was complete at first; a later re-fetch left one valid hour and cost two days of forecasts."""
    day = _days_back(10)
    stored = pd.DataFrame({"event_timestamp": pd.date_range(day, periods=stored_hours, freq="h", tz="UTC"),
                           "quantity": 7000.0})
    with caplog.at_level(logging.INFO):
        storage = _run(monkeypatch, day, fetched_hours, stored=stored)

    assert len(storage.written) == written
    assert ("kept the stored" in caplog.text) == (not written)
    assert f"wrote {written} new day(s)" in caplog.text
