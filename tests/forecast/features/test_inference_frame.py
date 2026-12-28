import datetime as dt

import numpy as np
import pandas as pd
import pytest

from winterload.forecast.features.dataset import (
    FALLBACK_WEEKS,
    LAG_COLUMNS,
    LAG_HOURS,
    TARGET_COLUMN,
    WEATHER_COLUMNS,
    assemble_inference_frame,
    assemble_training_frame,
)


def _load(start: str, end: str) -> pd.Series:
    index = pd.date_range(start, end, freq="h", tz="UTC", inclusive="left")
    return pd.Series(np.arange(len(index), dtype="float64"), index=index)


def _weather(target_day: dt.date) -> pd.DataFrame:
    hours = pd.date_range(pd.Timestamp(target_day - dt.timedelta(days=1), tz="UTC"),
                          pd.Timestamp(target_day + dt.timedelta(days=1), tz="UTC"), freq="h", inclusive="left")
    return pd.DataFrame({"event_timestamp": hours} | {column: 1.0 for column in WEATHER_COLUMNS})


@pytest.mark.parametrize(("target_day", "hours"), [
    (dt.date(2026, 11, 27), 24),
    (dt.date(2026, 3, 29), 23),   # clocks go forward
    (dt.date(2026, 10, 25), 25),  # clocks go back
])
def test_one_row_per_hour_of_the_local_day(target_day, hours):
    load = _load(str(target_day - dt.timedelta(days=8)), str(target_day + dt.timedelta(days=1)))
    frame = assemble_inference_frame(load, _weather(target_day), target_day)
    assert len(frame) == hours
    assert frame["event_timestamp"].iloc[0] == pd.Timestamp(target_day, tz="Europe/Zurich")
    assert TARGET_COLUMN not in frame.columns
    assert not frame[LAG_COLUMNS + WEATHER_COLUMNS].isna().any().any()


def test_an_hour_without_its_48h_lag_keeps_its_row_with_nan():
    target_day = dt.date(2026, 11, 27)
    # Load ends at 2026-11-25 17:00 UTC, so the 48h lag of 27 Nov from 17:00 UTC on is missing.
    load = _load("2026-11-19", "2026-11-25 17:00")
    load = load.reindex(pd.date_range("2026-11-19", "2026-11-28", freq="h", tz="UTC", inclusive="left"))
    frame = assemble_inference_frame(load, _weather(target_day), target_day)
    missing = frame.loc[frame["load_lag_48h"].isna(), "event_timestamp"]
    assert list(missing) == list(pd.date_range("2026-11-27 17:00", "2026-11-27 22:00", freq="h", tz="UTC"))
    assert not frame["load_lag_168h"].isna().any()


def test_a_lag_gap_of_up_to_3_hours_is_interpolated_and_a_longer_one_is_not():
    target_day = dt.date(2026, 11, 27)
    load = _load("2026-11-19", "2026-11-28")
    # The 168h lag of 26 Nov 23:00 to 27 Nov 01:00 UTC (3 hours), and of 27 Nov 10:00 to 13:00 UTC (4 hours)
    short = pd.date_range("2026-11-19 23:00", "2026-11-20 01:00", freq="h", tz="UTC")
    long = pd.date_range("2026-11-20 10:00", "2026-11-20 13:00", freq="h", tz="UTC")
    expected = load.copy()
    load[short.union(long)] = np.nan
    frame = assemble_inference_frame(load, _weather(target_day), target_day).set_index("event_timestamp")
    lag = frame["load_lag_168h"]
    assert list(lag[short + pd.Timedelta(hours=168)]) == list(expected[short])
    assert lag[long + pd.Timedelta(hours=168)].isna().all()
    assert lag.notna().sum() == len(frame) - len(long)


# The UTC day two days before TARGET_DAY, and the same day one week earlier.
TARGET_DAY = dt.date(2026, 11, 27)
GAP = pd.date_range("2026-11-25 00:00", "2026-11-25 23:00", freq="h", tz="UTC")
WEEK = pd.Timedelta(hours=168)


def _frame_with_gaps(*gaps: pd.DatetimeIndex) -> tuple[pd.Series, pd.DataFrame]:
    """15 days of history whose load values are the hours since the start, and the frame after removing `gaps`."""
    load = _load("2026-11-13", "2026-11-28")
    holed = load.copy()
    for gap in gaps:
        holed[gap] = np.nan
    frame = assemble_inference_frame(holed, _weather(TARGET_DAY), TARGET_DAY).set_index("event_timestamp")
    return load, frame


def test_a_missing_load_day_takes_the_readings_of_one_week_earlier():
    load, frame = _frame_with_gaps(GAP)
    assert len(frame) == 24
    assert not frame[LAG_COLUMNS].isna().any().any()
    in_gap = (frame.index - pd.Timedelta(hours=48)).isin(GAP)
    assert in_gap.any() and not in_gap.all()
    assert list(frame["lag_fallback"]) == list(in_gap)
    filled = frame.index[in_gap]
    assert list(frame.loc[filled, "load_lag_48h"]) == list(load[filled - pd.Timedelta(hours=48) - WEEK])


def test_a_lag_stays_nan_when_the_reading_one_week_earlier_is_missing_too():
    _, frame = _frame_with_gaps(GAP, GAP - WEEK)
    in_gap = (frame.index - pd.Timedelta(hours=48)).isin(GAP)
    assert frame.loc[in_gap, "load_lag_48h"].isna().all()
    assert not frame["lag_fallback"].any()


def test_a_lag_takes_the_newest_week_that_has_a_reading():
    load = _load("2026-10-20", "2026-11-28")
    holed = load.copy()
    for weeks in range(FALLBACK_WEEKS):
        holed[GAP - weeks * WEEK] = np.nan
    frame = assemble_inference_frame(holed, _weather(TARGET_DAY), TARGET_DAY).set_index("event_timestamp")
    in_gap = frame.index[(frame.index - pd.Timedelta(hours=48)).isin(GAP)]
    oldest = in_gap - pd.Timedelta(hours=48) - FALLBACK_WEEKS * WEEK
    assert list(frame.loc[in_gap, "load_lag_48h"]) == list(load[oldest])
    holed[GAP - (FALLBACK_WEEKS - 1) * WEEK] = load[GAP - (FALLBACK_WEEKS - 1) * WEEK]
    frame = assemble_inference_frame(holed, _weather(TARGET_DAY), TARGET_DAY).set_index("event_timestamp")
    newer = in_gap - pd.Timedelta(hours=48) - (FALLBACK_WEEKS - 1) * WEEK
    assert list(frame.loc[in_gap, "load_lag_48h"]) == list(load[newer])


def test_without_a_gap_the_lags_are_plain_shifts_and_nothing_is_marked():
    load, frame = _frame_with_gaps()
    assert not frame["lag_fallback"].any()
    for column, lag in zip(LAG_COLUMNS, LAG_HOURS):
        assert list(frame[column]) == list(load[frame.index - pd.Timedelta(hours=lag)])


def test_the_training_frame_has_no_fallback_and_drops_rows_with_a_missing_lag():
    load = _load("2026-11-13", "2026-11-28")
    load[GAP] = np.nan
    weather = pd.DataFrame({"event_timestamp": load.index} | {column: 1.0 for column in WEATHER_COLUMNS})
    frame = assemble_training_frame(load, weather, dt.date(2026, 11, 20))
    assert "lag_fallback" not in frame.columns
    assert not frame[LAG_COLUMNS].isna().any().any()
    stamps = pd.DatetimeIndex(frame["event_timestamp"])
    for lag in LAG_HOURS:
        assert not stamps.isin(GAP + pd.Timedelta(hours=lag)).any()
    assert len(stamps)
