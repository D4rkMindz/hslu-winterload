"""Query parameters with the bounds of docs/plans/ui.md section 2. The business guards live in
winterload.forecast.dashboard; their InvalidRequest becomes a 422 shaped like pydantic's."""

import datetime as dt
from typing import Annotated, Literal, NamedTuple

from fastapi import Depends, HTTPException, Query

from winterload.api.deps import Services, get_services
from winterload.forecast.dashboard import (
    FIRST_OVERVIEW_DAY,
    InvalidRequest,
    validate_forecast_day,
    validate_overview_range,
)

Role = Literal["champion", "challenger", "baseline"]
Current = Annotated[Services, Depends(get_services)]
DAY = dt.timedelta(days=1)


class DateRange(NamedTuple):
    start: dt.date
    end: dt.date


class WhatIf(NamedTuple):
    day: dt.date
    temp_offset: float
    cloud_scale: float
    radiation_scale: float
    holiday: str
    contributions: bool


def unprocessable(message: str) -> HTTPException:
    return HTTPException(422, detail=[{"type": "value_error", "loc": ["query"], "msg": message}])


def _range(s: Services, start: dt.date | None, end: dt.date | None, days_back: int, end_offset: int) -> DateRange:
    today = s.today()
    end = end if end is not None else today + end_offset * DAY
    start = start if start is not None else max(today - days_back * DAY, FIRST_OVERVIEW_DAY)
    try:
        validate_overview_range(start, end, today)
    except InvalidRequest as error:
        raise unprocessable(str(error)) from error
    return DateRange(start, end)


def overview_range(s: Current, start: Annotated[dt.date | None, Query()] = None,
                   end: Annotated[dt.date | None, Query()] = None) -> DateRange:
    return _range(s, start, end, 6, 1)


def heatmap_range(s: Current, start: Annotated[dt.date | None, Query()] = None,
                  end: Annotated[dt.date | None, Query()] = None) -> DateRange:
    return _range(s, start, end, 7, -1)


def runs_range(s: Current, start: Annotated[dt.date | None, Query()] = None,
               end: Annotated[dt.date | None, Query()] = None) -> DateRange:
    return _range(s, start, end, 29, 0)


def weather_day(s: Current, day: Annotated[dt.date | None, Query()] = None) -> dt.date:
    day = day if day is not None else s.today() + DAY
    try:
        validate_overview_range(day, day, s.today())
    except InvalidRequest as error:
        raise unprocessable(str(error)) from error
    return day


def what_if(
    s: Current,
    day: Annotated[dt.date | None, Query()] = None,
    temp_offset: Annotated[float, Query(ge=-10, le=10)] = 0.0,
    cloud_scale: Annotated[float, Query(ge=0, le=200)] = 100.0,
    radiation_scale: Annotated[float, Query(ge=0, le=200)] = 100.0,
    holiday: Literal["stored", "none", "full"] = "stored",
    contributions: bool = True,
) -> WhatIf:
    day = day if day is not None else s.today() + DAY
    try:
        validate_forecast_day(day, s.today())
    except InvalidRequest as error:
        raise unprocessable(str(error)) from error
    if temp_offset * 2 != round(temp_offset * 2):
        raise unprocessable("temp_offset must be a multiple of 0.5.")
    return WhatIf(day, temp_offset, cloud_scale, radiation_scale, holiday, contributions)
