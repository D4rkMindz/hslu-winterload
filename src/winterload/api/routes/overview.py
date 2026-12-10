"""2.1 to 2.4: the Overview page."""

import datetime as dt
from typing import Annotated

import pandas as pd
from fastapi import APIRouter, Depends, Query

from winterload.api import data
from winterload.api.params import Current, DateRange, Role, heatmap_range, overview_range, weather_day
from winterload.api.schemas import Heatmap, Kpis, Series, Weather
from winterload.api.shape import iso, num
from winterload.forecast.dashboard import error_heatmap
from winterload.forecast.features.dataset import WEATHER_COLUMNS
from winterload.forecast.inference import MODEL_ROLES

router = APIRouter(prefix="/api/overview")
DAY = dt.timedelta(days=1)


@router.get("/series", response_model=Series)
def series(s: Current, span: Annotated[DateRange, Depends(overview_range)]) -> dict:
    start, end = span
    index = data.local_hours(start, end)
    # One day of padding on both sides: the local days start and end on the neighbouring UTC days.
    frame = pd.DataFrame({"actual": data.actual(s, start - DAY, end + 2 * DAY).reindex(index)})
    for role in MODEL_ROLES:
        frame[role] = data.scheduled(s, role, start - DAY, end + 2 * DAY).reindex(index)
    ids = data.model_ids(s, start, end + DAY)
    return {
        "start": start.isoformat(), "end": end.isoformat(),
        "models": [{"role": role, "model_id": ids[role]} for role in MODEL_ROLES],
        "points": [{"time": iso(time), **{column: num(value) for column, value in row.items()}}
                   for time, row in frame.iterrows()],
    }


@router.get("/kpis", response_model=Kpis)
def kpis(s: Current) -> dict:
    return data.kpis(s)


@router.get("/weather", response_model=Weather)
def weather(s: Current, day: Annotated[dt.date, Depends(weather_day)]) -> dict:
    frame = data.inputs(s, day)
    return {"day": day.isoformat(),
            "points": [{"time": iso(row["event_timestamp"]), **{c: num(row[c]) for c in WEATHER_COLUMNS}}
                       for _, row in frame.iterrows()]}


@router.get("/heatmap", response_model=Heatmap)
def heatmap(s: Current, span: Annotated[DateRange, Depends(heatmap_range)],
            role: Annotated[Role, Query()] = "champion") -> dict:
    start, end = span
    index = data.local_hours(start, end)
    load = data.actual(s, start - DAY, end + 2 * DAY).reindex(index)
    forecast = data.scheduled(s, role, start - DAY, end + 2 * DAY).reindex(index)
    cells = error_heatmap(load, forecast)
    return {"role": role, "cells": [{"weekday": int(c.weekday), "hour": int(c.hour), "mape": num(c.mape),
                                     "n": int(c.n)} for c in cells.itertuples()]}
