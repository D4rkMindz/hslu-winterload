"""A source that is down is a 503 with a short fixed text: exception messages can hold hosts and credentials, so
they never reach the body, and the logs get the exception's name only."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError
from mlflow.exceptions import MlflowException

from winterload.errors import StageError
from winterload.repository.champion import ModelNotRegistered, TrackingUnavailable

logger = logging.getLogger(__name__)
MLFLOW_ERRORS = (TrackingUnavailable, ModelNotRegistered, MlflowException)
BIGQUERY_ERRORS = (GoogleAPIError, GoogleAuthError, StageError)
TEXT = {"mlflow": "MLflow is unavailable.", "bigquery": "BigQuery is unavailable."}


def source_of(error: Exception) -> str | None:
    """"mlflow" or "bigquery" for the errors of that source, else None. MLflow first: its errors are StageErrors."""
    if isinstance(error, MLFLOW_ERRORS):
        return "mlflow"
    return "bigquery" if isinstance(error, BIGQUERY_ERRORS) else None


def unavailable(source: str) -> JSONResponse:
    return JSONResponse(status_code=503, content={"error": TEXT[source], "source": source})


def register(app: FastAPI) -> None:
    def handler(source: str):
        async def handle(request: Request, error: Exception) -> JSONResponse:
            logger.warning("%s failed on %s: %s", source, request.url.path, type(error).__name__)
            return unavailable(source)
        return handle

    for error_type in MLFLOW_ERRORS:
        app.add_exception_handler(error_type, handler("mlflow"))
    for error_type in BIGQUERY_ERRORS:
        if error_type not in (TrackingUnavailable, ModelNotRegistered):
            app.add_exception_handler(error_type, handler("bigquery"))
