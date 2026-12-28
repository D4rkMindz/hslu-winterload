import datetime as dt

import numpy as np
import pandas as pd

from winterload.forecast.lifecycle.data_gate import load_problems, refit_problems

TODAY = dt.date(2026, 11, 26)


def _week():
    hours = pd.date_range("2026-11-19", "2026-11-26", freq="h", tz="UTC", inclusive="left")
    return pd.Series(7000.0, index=hours)


def test_a_complete_week_has_no_problems():
    assert load_problems(_week(), TODAY) == []


def test_three_missing_hours_on_a_final_day_pass():
    load = _week()
    load.loc["2026-11-20 00:00":"2026-11-20 02:00"] = np.nan
    assert load_problems(load, TODAY) == []


def test_four_missing_hours_name_the_day_and_the_count():
    load = _week()
    load.loc["2026-11-20 00:00":"2026-11-20 03:00"] = np.nan
    [line] = load_problems(load, TODAY)
    assert "2026-11-20" in line
    assert "4 of 24" in line


def test_yesterday_may_be_partial():
    load = _week()
    load.loc["2026-11-25"] = np.nan
    assert load_problems(load, TODAY) == []


def test_a_refit_at_least_as_good_as_the_winner_passes():
    assert refit_problems(0.02, 0.03) == []
    assert refit_problems(0.03, 0.03) == []


def test_a_refit_worse_than_the_winner_is_one_problem():
    [line] = refit_problems(0.04, 0.03)
    assert "4.00%" in line and "3.00%" in line
