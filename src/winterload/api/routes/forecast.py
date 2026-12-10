"""2.5: one day's forecast with the what-if on the champion."""

import datetime as dt
from typing import Annotated

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends

from winterload.api import data
from winterload.api.params import Current, WhatIf, what_if
from winterload.api.schemas import Forecast
from winterload.api.shape import integer, iso, num
from winterload.forecast.dashboard import apply_what_if, contributions, is_in_sample
from winterload.forecast.features.dataset import CALENDAR_COLUMNS, LAG_COLUMNS, WEATHER_COLUMNS
from winterload.forecast.inference import split_complete
from winterload.forecast.model.baseline import seasonal_naive_forecast

router = APIRouter(prefix="/api")
DAY = dt.timedelta(days=1)
WEEKDAY_FIELDS = ("hour", "day_of_week", "month", "is_weekend")


@router.get("/forecast", response_model=Forecast)
def forecast(s: Current, ask: Annotated[WhatIf, Depends(what_if)]) -> dict:
    info = s.serving()
    model, model_id = s.model()
    stored = data.inputs(s, ask.day)
    # apply_what_if copies, so the cached frame stays as stored; baseline and actual come from it unchanged.
    changed = apply_what_if(stored, ask.temp_offset, ask.cloud_scale, ask.radiation_scale, ask.holiday)
    columns = model.feature_columns
    complete, skipped = split_complete(changed, columns)
    champion = pd.Series(model.predict(complete) if len(complete) else [], index=complete["event_timestamp"])
    contribs, expected = None, None
    if ask.contributions and len(complete):
        contribs, expected = contributions(model, complete)
        contribs.index = complete["event_timestamp"]
    load = data.actual(s, ask.day - DAY, ask.day + 2 * DAY)
    baseline = pd.Series(seasonal_naive_forecast(stored), index=stored["event_timestamp"])
    skipped_set = set(skipped)
    hours = []
    for _, row in changed.iterrows():
        time = row["event_timestamp"]
        is_skipped = time in skipped_set
        inputs = {c: num(row[c]) for c in (*WEATHER_COLUMNS, "holiday_share_ch", *LAG_COLUMNS)
                  if c in changed.columns}
        inputs |= {c: integer(row[c]) for c in WEEKDAY_FIELDS if c in CALENDAR_COLUMNS}
        hours.append({
            "time": iso(time), "skipped": is_skipped,
            "missing": [c for c in columns if pd.isna(row[c])],
            "actual": num(load.get(time, np.nan)),
            "champion": None if is_skipped else num(champion[time]),
            "baseline": num(baseline[time]),
            "inputs": inputs,
            "contributions": ({c: float(v) for c, v in contribs.loc[time].items()}
                              if contribs is not None and not is_skipped else None),
        })
    return {
        "day": ask.day.isoformat(), "model_id": model_id,
        "in_sample": is_in_sample(ask.day, info.training_end),
        "training_end": info.training_end.isoformat() if info.training_end else None,
        "training_end_source": info.training_end_source,
        "what_if": {"temp_offset": ask.temp_offset, "cloud_scale": ask.cloud_scale,
                    "radiation_scale": ask.radiation_scale, "holiday": ask.holiday},
        "expected_value": expected, "hours": hours,
    }
