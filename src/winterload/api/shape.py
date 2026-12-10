"""Small conversions from pandas values to the JSON of the contract: NaN is null, times are Zurich ISO strings."""

import math
from typing import Any

import pandas as pd

from winterload.forecast.features.dataset import ZURICH_TZ


def num(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)


def text(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def iso(value: Any) -> str:
    """Naive timestamps from the store are UTC."""
    stamp = pd.Timestamp(value)
    stamp = stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp
    return stamp.tz_convert(ZURICH_TZ).isoformat()


def integer(value: Any) -> int | None:
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else int(value)
