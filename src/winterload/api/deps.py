"""What the routes need from the outside, behind one dependency tests replace with fakes. Everything real is
built lazily, so importing the app needs no credentials and no reachable MLflow (architecture guide section 7)."""

import datetime as dt
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from zoneinfo import ZoneInfo

from winterload.api.cache import TTLCache
from winterload.forecast.features.dataset import ZURICH_TZ
from winterload.repository.champion import SERVING_ALIAS, ServingInfo, TrackingUnavailable

SERVING_CHECK_SECONDS = 60.0
# A visitor gets an expired page read at once while it is refreshed, up to this age.
MAX_STALE_SECONDS = 6 * 3600.0


@dataclass
class Services:
    """`champion` offers `serving_info()`, `load_model(alias)` and `runs_table(experiments, since)`."""
    storage: Any
    champion: Any
    now: Callable[[], dt.datetime]
    cache: TTLCache = field(default_factory=lambda: TTLCache(max_stale=MAX_STALE_SECONDS))
    _serving: TTLCache = field(default_factory=lambda: TTLCache(SERVING_CHECK_SECONDS))
    _model: tuple[str, Any, str] | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def today(self) -> dt.date:
        return self.now().astimezone(ZoneInfo(ZURICH_TZ)).date()

    def serving(self) -> ServingInfo:
        """The registry is asked at most once a minute."""
        return self._serving.get_or_set(("serving",), self.champion.serving_info)

    def model(self) -> tuple[Any, str]:
        """The champion and its model_id; reloaded only when the alias points at another version."""
        version = self.serving().version
        with self._lock:
            if self._model is None or self._model[0] != version:
                model, model_id = self.champion.load_model(SERVING_ALIAS)
                self._model = (model_id.rsplit("/", 1)[-1], model, model_id)
            return self._model[1], self._model[2]


class _LazyChampion:
    """`ChampionRepository.__init__` pings MLflow, so it is built on first use and again after a
    TrackingUnavailable, instead of at startup."""

    def __init__(self) -> None:
        self._repository: Any = None
        self._lock = threading.Lock()

    def _call(self, name: str, *args: Any) -> Any:
        with self._lock:
            if self._repository is None:
                from winterload.repository.factory import champion_repository
                self._repository = champion_repository()
            repository = self._repository
        try:
            return getattr(repository, name)(*args)
        except TrackingUnavailable:
            with self._lock:
                self._repository = None
            raise
        except OSError as error:
            # Network errors here are MLflow's; errors.py cannot map OSError, BigQuery's client raises it too.
            with self._lock:
                self._repository = None
            raise TrackingUnavailable(type(error).__name__) from error

    def serving_info(self) -> ServingInfo:
        return self._call("serving_info")

    def load_model(self, alias: str) -> Any:
        return self._call("load_model", alias)

    def runs_table(self, experiments: list[str], since: dt.datetime) -> Any:
        return self._call("runs_table", experiments, since)


_services: Services | None = None
_services_lock = threading.Lock()


def get_services() -> Services:
    global _services
    with _services_lock:
        if _services is None:
            from winterload.storage import get_storage
            _services = Services(get_storage(), _LazyChampion(), lambda: dt.datetime.now(dt.UTC))
        return _services
