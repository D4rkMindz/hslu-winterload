"""An in-process TTL cache: the UI's pages are the same for every visitor, and BigQuery and MLflow are slow."""

import logging
import threading
import time
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


class TTLCache:
    def __init__(self, ttl_seconds: float = 600.0, clock: Callable[[], float] = time.monotonic,
                 max_stale: float = 0.0) -> None:
        self._ttl = ttl_seconds
        self._max_stale = max_stale
        self._refreshing: set[tuple] = set()
        self._clock = clock
        self._entries: dict[tuple, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get_or_set[T](self, key: tuple, factory: Callable[[], T]) -> T:
        """The fresh value for `key`, else the result of `factory`. An expired value younger than `max_stale` seconds
        is returned at once, and one background thread per key refreshes it. Exceptions are never cached. The factory
        runs outside the lock, so two cold requests may both compute (shortcut: fine at this traffic)."""
        now = self._clock()
        with self._lock:
            hit = self._entries.get(key)
            if hit is not None:
                age = now - hit[0]
                if age < self._ttl:
                    return hit[1]
                if age < self._max_stale:
                    if key not in self._refreshing:
                        self._refreshing.add(key)
                        threading.Thread(target=self._refresh, args=(key, factory), daemon=True).start()
                    return hit[1]
        value = factory()
        self._store(key, value)
        return value

    def _refresh(self, key: tuple, factory: Callable[[], Any]) -> None:
        try:
            self._store(key, factory())
        except Exception:
            logger.warning("Refreshing %s failed, the old value stays", key, exc_info=True)
        finally:
            with self._lock:
                self._refreshing.discard(key)

    def _store(self, key: tuple, value: Any) -> None:
        with self._lock:
            self._entries[key] = (self._clock(), value)
            if len(self._entries) > 512:
                keep = max(self._ttl, self._max_stale)
                self._entries = {k: v for k, v in self._entries.items() if self._clock() - v[0] < keep}
