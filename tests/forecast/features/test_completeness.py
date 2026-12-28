import datetime as dt

import numpy as np
import pandas as pd
import pytest

from winterload.forecast.features.completeness import (
    implausible_days,
    implausible_load,
    is_final,
    local_hours,
    revision,
)


@pytest.mark.parametrize("day,hours", [
    (dt.date(2026, 3, 29), 23), (dt.date(2026, 10, 25), 25), (dt.date(2026, 6, 1), 24),
])
def test_local_hours(day, hours):
    assert local_hours(day) == hours


def test_is_final_from_two_days_back():
    today = dt.date(2026, 11, 26)
    assert is_final(dt.date(2026, 11, 24), today)
    assert not is_final(dt.date(2026, 11, 25), today)


def test_implausible_load_flags_198_but_not_2816_mw():
    flags = implausible_load(pd.DataFrame({"quantity": [198.0, 2816.0]}))
    assert list(flags) == [True, False]


def test_implausible_load_flags_the_stuck_24781_mw_but_not_the_12234_mw_peak():
    # 24,781 MW: the source's stuck reading of 17.11.2026; 12,234 MW: the highest real hour before it.
    flags = implausible_load(pd.DataFrame({"quantity": [24781.0, 12234.0]}))
    assert list(flags) == [True, False]


def _clean_load(start="2025-10-01", end="2026-12-31"):
    hours = pd.date_range(start, end, freq="h", tz="UTC", inclusive="left")
    return pd.Series(7000 + 1000 * np.sin(2 * np.pi * hours.hour / 24), index=hours)


def _rejected_days(load):
    flags = implausible_days(load)
    return sorted({hour.date().isoformat() for hour in flags.index[flags]})


def test_a_clean_history_rejects_no_day():
    assert _rejected_days(_clean_load()) == []


@pytest.mark.parametrize("change", [
    lambda day: day * 0.6,  # a whole day too low, as on 21.11.2026
    lambda day: day * 1.4,  # a whole day too high, as on 03.12.2026
    lambda day: day.where(day.index.hour != 3, day * 0.5),  # one collapsed hour, as on 25.11.2026
    lambda day: day.where(day.index.hour != 12, day * 1.8),  # one hour jumping up
])
def test_a_broken_day_is_rejected_whole(change):
    load = _clean_load()
    load.loc["2026-11-18"] = change(load.loc["2026-11-18"])
    flags = implausible_days(load)
    assert _rejected_days(load) == ["2026-11-18"]
    assert flags.loc["2026-11-18"].all()


def test_a_low_public_holiday_is_not_rejected():
    load = _clean_load()
    load.loc["2026-12-25"] *= 0.6
    assert _rejected_days(load) == []


def test_without_a_year_of_history_only_the_jumps_count():
    load = _clean_load()
    load.loc["2025-11-18"] *= 0.6
    load.loc["2025-11-19 12:00"] *= 1.8
    assert _rejected_days(load) == ["2025-11-19"]


@pytest.mark.parametrize("equal_hours,rejected", [(3, []), (4, ["2026-11-18"])])
def test_the_same_value_four_hours_in_a_row_rejects_the_day(equal_hours, rejected):
    load = _clean_load()
    load.loc[pd.date_range("2026-11-18 10:00", periods=equal_hours, freq="h", tz="UTC")] = 7000.0
    assert _rejected_days(load) == rejected


# 2,500 MW at noon stays inside the jump limit (50%) and the reference bounds, so only the spike rule sees it.
@pytest.mark.parametrize("offset", [2500.0, -2500.0])
def test_an_hour_far_from_both_neighbours_rejects_the_day(offset):
    load = _clean_load()
    load.loc["2026-11-18 12:00"] += offset
    assert _rejected_days(load) == ["2026-11-18"]


def test_a_steep_ramp_is_not_a_spike():
    load = _clean_load()
    ramp = [7000.0, 8500.0, 10000.0, 8500.0, 7000.0]
    load.loc[pd.date_range("2026-11-18 10:00", periods=len(ramp), freq="h", tz="UTC")] = ramp
    assert _rejected_days(load) == []


def test_a_public_holiday_with_a_stuck_run_is_rejected():
    load = _clean_load()
    load.loc[pd.date_range("2026-12-25 10:00", periods=4, freq="h", tz="UTC")] = 7000.0
    assert _rejected_days(load) == ["2026-12-25"]


def test_the_lone_13824_mw_of_the_ms3_review_rejects_17_november():
    load = _clean_load()
    # The 7 hours of 24,781 MW and 15 of 672 MW are outside the bounds, so they arrive here as NaN.
    load.loc["2026-11-17 00:00":"2026-11-17 22:00"] = np.nan
    load.loc["2026-11-17 23:00"] = 13824.0
    load.loc["2026-11-18 00:00"] = 6950.0
    flags = implausible_days(load)
    # The one hour left is also far off the year before, so the spike and reference rules can't be separated here.
    assert flags.loc["2026-11-17"].all()
    assert not flags.loc["2026-11-19"].any()


def _stored(quantity, start="2026-11-18"):
    hours = pd.date_range(start, periods=len(quantity), freq="h", tz="UTC")
    return pd.DataFrame({"event_timestamp": hours, "quantity": quantity})


def test_revision_is_the_mean_relative_change_of_the_shared_hours():
    stored = _stored([7000.0, 8000.0])
    assert revision(stored, stored.copy()) == 0
    assert revision(stored, _stored([7700.0, 8800.0])) == pytest.approx(0.1)


def test_revision_without_a_shared_hour_is_unknown():
    stored = _stored([7000.0])
    assert revision(stored, _stored([7000.0], start="2026-11-19")) is None
    assert revision(stored, pd.DataFrame()) is None
    assert revision(pd.DataFrame(), stored) is None
