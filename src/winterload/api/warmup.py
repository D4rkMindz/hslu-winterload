"""Fills the caches before a visitor asks: on 28.12.2026 the first visitor waited 22 s for /api/story and 13 s for
/api/model. It calls the route functions behind the pages, so it warms exactly the keys they read.
"""

import logging
import threading
import time
from collections.abc import Callable

from winterload.api.deps import Services
from winterload.api.params import runs_range, what_if
from winterload.api.routes.forecast import forecast
from winterload.api.routes.model import drift, model
from winterload.api.routes.overview import kpis
from winterload.api.routes.runs import runs
from winterload.api.routes.story import story

logger = logging.getLogger(__name__)

# The stored data changes about once a day and a visitor gets the kept value at once (max_stale in
# winterload.api.deps), so a round every 5 minutes would only add BigQuery queries.
WARMUP_INTERVAL_SECONDS = 1800.0


def warm(services: Services) -> None:
    calls: dict[str, Callable[[], object]] = {
        "story": lambda: story(services),
        "model": lambda: model(services),
        "drift": lambda: drift(services, 90),
        "kpis": lambda: kpis(services),
        "runs": lambda: runs(services, runs_range(services), "all"),
        "forecast": lambda: forecast(services, what_if(services)),
    }
    for name, call in calls.items():
        try:
            call()
        except Exception:
            logger.warning("Warming %s failed", name, exc_info=True)


def start_warmup(services_factory: Callable[[], Services],
                 interval_seconds: float = WARMUP_INTERVAL_SECONDS) -> threading.Thread:
    """Warms at once and then every `interval_seconds`, in one daemon thread."""

    def loop() -> None:
        while True:
            try:
                warm(services_factory())
            except Exception:
                logger.warning("Warm-up failed", exc_info=True)
            time.sleep(interval_seconds)

    thread = threading.Thread(target=loop, name="warmup", daemon=True)
    thread.start()
    return thread
