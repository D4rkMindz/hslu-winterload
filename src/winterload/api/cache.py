"""An in-process TTL cache: the UI's pages are the same for every visitor, and BigQuery and MLflow are slow."""

import threading
import time
from collections.abc import Callable
from typing import Any


class TTLCache:
    def __init__(self, ttl_seconds: float = 600.0, clock: Callable[[], float] = time.monotonic) -> None:
        self._ttl = ttl_seconds
        self._clock = clock
        self._entries: dict[tuple, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get_or_set[T](self, key: tuple, factory: Callable[[], T]) -> T:
        """The fresh value for `key`, else the result of `factory`. Exceptions are never cached. The factory runs
        outside the lock, so two cold requests may both compute (shortcut: fine at this traffic)."""
        now = self._clock()
        with self._lock:
            hit = self._entries.get(key)
            if hit is not None and now - hit[0] < self._ttl:
                return hit[1]
        value = factory()
        with self._lock:
            self._entries[key] = (self._clock(), value)
            if len(self._entries) > 512:
                self._entries = {k: v for k, v in self._entries.items() if now - v[0] < self._ttl}
        return value
