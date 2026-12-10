"""2.6 and 2.7: the serving model and its drift monitoring."""

from typing import Annotated

from fastapi import APIRouter, Query

from winterload.api import data
from winterload.api.params import Current
from winterload.api.schemas import Drift, ModelInfo
from winterload.api.shape import iso, text
from winterload.forecast.dashboard import MLFLOW_UI, drift_history, drift_latest
from winterload.repository.champion import REGISTERED_MODEL_NAME, SERVING_ALIAS

router = APIRouter(prefix="/api")


@router.get("/model", response_model=ModelInfo)
def model(s: Current) -> dict:
    info = s.serving()
    return {
        "registered_model": REGISTERED_MODEL_NAME, "alias": SERVING_ALIAS, "version": info.version,
        "created_at": iso(info.created_at), "model_id": info.model_id,
        "tags": {"holdout_mape": info.holdout_mape, "promoted_at": info.promoted_at,
                 "training_end": info.training_end.isoformat() if info.training_end else None,
                 "training_end_source": info.training_end_source},
        "links": {"model": f"{MLFLOW_UI}/#/models/{REGISTERED_MODEL_NAME}/versions/{info.version}",
                  "mlflow": MLFLOW_UI},
    }


def drift_payload(s: Current, days: int) -> dict:
    table = data.drift_table(s, days)
    latest = drift_latest(table)
    if latest is not None:
        latest["reference_kind"] = text(latest["reference_kind"])
        latest["columns"] = [{**c, "method": text(c["method"])} for c in latest["columns"]]
    return {"latest": latest, "history": drift_history(table)}


@router.get("/drift", response_model=Drift)
def drift(s: Current, days: Annotated[int, Query(ge=1, le=365)] = 90) -> dict:
    return drift_payload(s, days)
