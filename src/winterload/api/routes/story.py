"""2.9: the landing page in one call. A part whose source is down is null and named in `unavailable`; only when
every part fails is it a 503."""

import datetime as dt
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from winterload.api import data
from winterload.api.errors import source_of, unavailable
from winterload.api.params import Current
from winterload.api.routes.model import drift_payload
from winterload.api.routes.runs import run_items
from winterload.api.schemas import Story
from winterload.forecast.dashboard import FIRST_OVERVIEW_DAY

router = APIRouter(prefix="/api")
DAY = dt.timedelta(days=1)


@router.get("/story", response_model=Story)
def story(s: Current) -> dict | JSONResponse:
    today = s.today()
    down: list[str] = []

    def part(fn: Callable[[], Any]) -> Any:
        try:
            return fn()
        except Exception as error:
            source = source_of(error)
            if source is None:
                raise
            if source not in down:
                down.append(source)
            return None

    def load_and_mape() -> tuple[dict | None, dict]:
        kpis = data.kpis(s)
        newest = kpis["freshness"]["newest_load_hour"]
        mw = kpis["freshness"]["newest_mw"]
        return ({"newest_hour": newest, "newest_mw": mw} if newest and mw is not None else None,
                {"champion": kpis["mape_7d"]["champion"], "baseline": kpis["mape_7d"]["baseline"]})

    def model() -> dict:
        info = s.serving()
        return {"model_id": info.model_id, "holdout_mape": info.holdout_mape, "promoted_at": info.promoted_at}

    def drift() -> dict | None:
        latest = drift_payload(s, 90)["latest"]
        return latest and {k: latest[k] for k in ("drift_share", "threshold_share", "started_at")}

    both = part(load_and_mape)
    parts = {
        "model": part(model), "drift": part(drift),
        "forecast_runs_30d": part(lambda: len(run_items(s, max(today - 29 * DAY, FIRST_OVERVIEW_DAY), today))),
    }
    if both is None and all(v is None for v in parts.values()):
        return unavailable(down[0])
    return {"load": both and both[0], "mape_7d": both and both[1], **parts, "unavailable": down}

