"""2.8: the forecast runs."""

import datetime as dt
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, Depends, Query

from winterload.api import data
from winterload.api.params import Current, DateRange, runs_range
from winterload.api.schemas import Runs
from winterload.api.shape import iso, text
from winterload.forecast.inference import CHAMPION, MODEL_ROLES, SCHEDULED

router = APIRouter(prefix="/api")


def run_items(s: Current, start: dt.date, end: dt.date) -> list[dict]:
    table = data.runs(s, start, end + dt.timedelta(days=1))
    items = []
    for _, run in table.iterrows():
        target = pd.Timestamp(run["target_day"]).date()
        expected = len(data.local_hours(target, target))
        written = {role: int(run[f"rows_{role}"]) for role in MODEL_ROLES}
        # A scheduled run owes the champion every hour; a manual run may ask for one role only.
        if run["run_type"] == SCHEDULED:
            skipped = max(expected - written[CHAMPION], 0)
        else:
            skipped = max(expected - max(written.values()), 0) if any(written.values()) else 0
        items.append({
            "id": run["id"], "started_at": iso(run["started_at"]), "completed_at": iso(run["completed_at"]),
            "target_day": target.isoformat(), "run_type": run["run_type"],
            "kestra_execution_id": text(run["kestra_execution_id"]), "rows_written": written,
            "skipped_hours": skipped,
        })
    return items[::-1]


@router.get("/runs", response_model=Runs)
def runs(s: Current, span: Annotated[DateRange, Depends(runs_range)],
         run_type: Annotated[Literal["all", "scheduled", "manual"], Query()] = "all") -> dict:
    items = run_items(s, *span)
    return {"runs": [r for r in items if run_type == "all" or r["run_type"] == run_type]}
