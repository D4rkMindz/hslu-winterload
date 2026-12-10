"""The public, read-only API of the winterload UI: `uvicorn winterload.api:app`. See docs/plans/ui.md."""

from winterload.api.app import app

__all__ = ["app"]
