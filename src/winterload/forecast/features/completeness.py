"""When a backfilled day counts as complete, reviewer point A4. Pure: the pipelines pass in the frame and today."""
import datetime as dt

import pandas as pd

from winterload.forecast.features.dataset import local_day_bounds
from winterload.forecast.features.holidays_ch import is_holiday_ch

# Below this the Swiss load is a broken reading, not a quiet night: the lowest real hour since 2024 is ~2,800 MW.
LOAD_FLOOR_MW = 2000.0
# Above this it is a broken reading too: the highest hour up to October 2026 is 12,234 MW, and the source stuck at
# 24,781 MW on 17.11.2026 (MS3 review C1: those hours drove the 7-day MAPE to 110% and the holdout MAPE to ~20%).
LOAD_CEILING_MW = 15000.0
# The source also breaks inside those bounds: from November 2026 whole days run 30% low or 80% high, or jump between
# hours (Energy-Charts shows the same). A day whose load leaves this band around the same hours a year earlier is
# broken. 0.7..1.3 rejects no day of the test year. The recent weeks make no reference: in November 2026 too many of
# them are broken, some just inside the band, and they made the following weeks look broken.
LOAD_RATIO_BOUNDS = (0.7, 1.3)
# A single collapsed hour, as on 03., 20. and 25.11.2026: real hours stay above 65% of the year before.
MIN_HOUR_RATIO = 0.55
# Real hour-to-hour changes stay below ~40% (holiday mornings), broken days jump by 50-150%.
MAX_HOURLY_JUMP = 0.5
# 51..53 weeks: the same weekday, around the same date a year earlier. A median of the three survives one broken week.
REFERENCE_WEEKS = (51, 52, 53)
DAY_CHECK_LOOKBACK = dt.timedelta(weeks=max(REFERENCE_WEEKS))
# ENTSO-E and ERA5 fill in recent days later. Only a day this old must be complete.
FINAL_AFTER = dt.timedelta(days=2)


def local_hours(day: dt.date) -> int:
    """23, 24 or 25: the hours of a Zurich local day."""
    start, end = local_day_bounds(day)
    return int((end - start).total_seconds() // 3600)


def is_final(day: dt.date, today: dt.date) -> bool:
    return day <= today - FINAL_AFTER


def implausible_load(frame: pd.DataFrame) -> pd.Series:
    """True for each row whose `quantity` lies outside LOAD_FLOOR_MW..LOAD_CEILING_MW."""
    return ~frame["quantity"].between(LOAD_FLOOR_MW, LOAD_CEILING_MW)


def implausible_days(load: pd.Series) -> pd.Series:
    """True for every hour of a UTC day whose load is a broken reading, whole days only.

    `load` is hourly with NaN gaps. A day is broken when an hour jumps by more than MAX_HOURLY_JUMP from the one
    before, when an hour falls below MIN_HOUR_RATIO of its reference, or when the day's load leaves
    LOAD_RATIO_BOUNDS around its reference. The reference is the median of the same hours REFERENCE_WEEKS weeks
    earlier (at least two of them, and only where those days were accepted). Without a year of history, only the
    jump counts. Public holidays (`is_holiday_ch`) are never rejected: their load is low by nature.
    """
    accepted = load.copy()
    days = load.index.floor("D")
    low, high = LOAD_RATIO_BOUNDS
    broken = []
    for day in days.unique():
        hours = load.index[days == day]
        # shortcut: the UTC date stands for the Zurich date, 1-2 hours off at midnight; fine for a day-level check.
        if is_holiday_ch(day.date()):
            continue
        values = load.loc[hours]
        earlier = pd.concat([accepted.reindex(hours - week * pd.Timedelta(weeks=1)).set_axis(hours)
                             for week in REFERENCE_WEEKS], axis=1)
        reference = earlier.median(axis=1).where(earlier.count(axis=1) >= 2)
        both = values.notna() & reference.notna()
        ratio = values[both].sum() / reference[both].sum() if both.any() else None
        lowest_hour = (values / reference).min()
        jump = (values / values.shift(1) - 1).abs().max()
        if jump > MAX_HOURLY_JUMP or lowest_hour < MIN_HOUR_RATIO or (ratio is not None and not low <= ratio <= high):
            accepted.loc[hours] = float("nan")
            broken.append(day)
    return pd.Series(days.isin(broken), index=load.index)
