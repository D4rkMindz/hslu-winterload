"""The FastAPI app: read-only (GET only), no docs endpoints, no CORS (the Nuxt BFF calls it server-side)."""

from fastapi import FastAPI

from winterload.api import errors
from winterload.api.routes import forecast, health, model, overview, runs, story

app = FastAPI(title="winterload", docs_url=None, redoc_url=None, openapi_url=None)
for module in (health, overview, forecast, model, runs, story):
    app.include_router(module.router)
errors.register(app)
