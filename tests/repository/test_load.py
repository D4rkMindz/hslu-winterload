import datetime as dt

import numpy as np
import pandas as pd

from winterload.forecast.features.completeness import DAY_CHECK_LOOKBACK
from winterload.repository.load import LoadRepository


class FakeStorage:
    def __init__(self, tables):
        self.tables = tables
        self.calls = []

    def read_range(self, table, start, end):
        self.calls.append((table, start, end))
        return self.tables.get(table, pd.DataFrame())


def test_hourly_averages_duplicates_and_fills_gaps_with_nan():
    start, end = dt.date(2025, 7, 1), dt.date(2025, 7, 2)
    rows = pd.DataFrame({
        "event_timestamp": pd.to_datetime(["2025-07-01 00:00", "2025-07-01 00:00", "2025-07-01 02:00"], utc=True),
        "quantity": [7000.0, 8000.0, 9000.0],
    })
    storage = FakeStorage({"energy_load": rows})
    series = LoadRepository(storage).hourly(start, end)
    # A year more, the reference of the day check.
    assert storage.calls == [("energy_load", start - DAY_CHECK_LOOKBACK, end)]
    assert len(series) == 24
    assert series.index[0] == pd.Timestamp("2025-07-01 00:00", tz="UTC")
    assert series.index[-1] == pd.Timestamp("2025-07-01 23:00", tz="UTC")
    assert series.iloc[0] == 7500.0
    assert np.isnan(series.iloc[1])
    assert series.iloc[2] == 9000.0
    assert series.isna().sum() == 22


def test_hourly_drops_implausible_stored_rows():
    # MS3 review C1: the source stuck at 24,781 MW on 17.11.2026, and rows stored before the ceiling stay in the store.
    rows = pd.DataFrame({
        "event_timestamp": pd.to_datetime(["2026-11-17 00:00", "2026-11-17 01:00"], utc=True),
        "quantity": [24781.0, 8500.0],
    })
    series = LoadRepository(FakeStorage({"energy_load": rows})).hourly(dt.date(2026, 11, 17), dt.date(2026, 11, 18))
    assert np.isnan(series.iloc[0])
    assert series.iloc[1] == 8500.0


def test_hourly_masks_a_broken_day_against_the_year_before():
    hours = pd.date_range("2025-11-01", "2026-11-20", freq="h", tz="UTC", inclusive="left")
    # A daily shape: a constant load would count as a stuck meter.
    quantity = pd.Series(7000.0 + 20.0 * hours.hour, index=hours)
    quantity.loc["2026-11-18"] *= 0.6
    rows = pd.DataFrame({"event_timestamp": hours, "quantity": quantity.to_numpy()})
    series = LoadRepository(FakeStorage({"energy_load": rows})).hourly(dt.date(2026, 11, 17), dt.date(2026, 11, 20))
    assert series.loc["2026-11-18"].isna().all()
    assert series.loc["2026-11-17"].notna().all() and series.loc["2026-11-19"].notna().all()


def test_stored_day_returns_the_raw_rows_of_that_day():
    rows = pd.DataFrame({
        "event_timestamp": pd.to_datetime(["2026-11-17 00:00", "2026-11-17 01:00"], utc=True),
        "quantity": [24781.0, 672.0],
    })
    storage = FakeStorage({"energy_load": rows})

    stored = LoadRepository(storage).stored_day(dt.date(2026, 11, 17))

    assert storage.calls == [("energy_load", dt.date(2026, 11, 17), dt.date(2026, 11, 18))]
    pd.testing.assert_frame_equal(stored, rows)
