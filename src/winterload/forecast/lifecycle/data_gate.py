"""Decides whether the newest load is good enough to replace the serving model, MS3 review A1. The refit of every
comparison trains on all rows up to the run day, so broken hours of the last days would reach the served model. If a
check fails, the serving version stays and the execution ends in WARNING.
"""

import datetime as dt

import pandas as pd

from winterload.forecast.features.completeness import is_final
from winterload.forecast.features.dataset import MAX_LAG_GAP_HOURS

GATE_WINDOW = dt.timedelta(days=7)


def load_problems(load: pd.Series, today: dt.date) -> list[str]:
    """One line per final day of `load` that lacks too many hours. `load` comes from LoadRepository.hourly: one value
    per UTC hour, NaN where a reading is missing or was rejected as implausible, so a broken day counts as missing.
    Up to MAX_LAG_GAP_HOURS missing hours pass, because the lags interpolate them."""
    problems = []
    for day, hours in load.groupby(load.index.floor("D")):
        missing = int(hours.isna().sum())
        if is_final(day.date(), today) and missing > MAX_LAG_GAP_HOURS:
            problems.append(f"{day.date()}: {missing} of {len(hours)} load hours missing or rejected")
    return problems


def refit_problems(refit_mape: float, winner_mape: float) -> list[str]:
    """The refit has seen the holdout, so it must score at least as well there as the winner that has not."""
    if refit_mape <= winner_mape:
        return []
    return [f"the refit scores {refit_mape:.2%} on hours it trained on, the winner {winner_mape:.2%} on unseen ones"]
