import datetime as dt

import numpy as np
import pandas as pd
import pytest

from winterload.forecast.features.completeness import implausible_days, implausible_load, is_final, local_hours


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


def test_a_public_holiday_is_never_rejected():
    load = _clean_load()
    load.loc["2026-12-25"] *= 0.6
    assert _rejected_days(load) == []


def test_without_a_year_of_history_only_the_jumps_count():
    load = _clean_load()
    load.loc["2025-11-18"] *= 0.6
    load.loc["2025-11-19 12:00"] *= 1.8
    assert _rejected_days(load) == ["2025-11-19"]
