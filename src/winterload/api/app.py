"""The FastAPI app: read-only (GET only), no docs endpoints, no CORS (the Nuxt BFF calls it server-side)."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from winterload.api import errors
from winterload.api.deps import get_services
from winterload.api.routes import forecast, health, model, overview, runs, story
from winterload.api.warmup import start_warmup


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Only the API image sets WARMUP, so tests and local imports start no thread.
    if os.environ.get("WARMUP") == "1":
        start_warmup(get_services)
    yield


app = FastAPI(title="winterload", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
for module in (health, overview, forecast, model, runs, story):
    app.include_router(module.router)
errors.register(app)
