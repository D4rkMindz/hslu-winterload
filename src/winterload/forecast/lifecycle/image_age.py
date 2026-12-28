"""Decides whether the running image lags behind main, MS3 review B2."""

import datetime as dt

# CI and "Publish image" take minutes. A day leaves room for a server that pulls only once a day.
MAX_IMAGE_LAG = dt.timedelta(days=1)


def image_is_stale(oldest_missing: dt.datetime | None, now: dt.datetime) -> bool:
    """True when the image lacks a commit of main that is older than MAX_IMAGE_LAG. `oldest_missing` is the date of
    the oldest such commit, None if there is none. The oldest one counts: with a commit every day the newest is never
    a day old, and a stale image would stay unnoticed."""
    return oldest_missing is not None and now - oldest_missing > MAX_IMAGE_LAG
