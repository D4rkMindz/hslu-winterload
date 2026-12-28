import datetime as dt

from winterload.forecast.lifecycle.image_age import image_is_stale

NOW = dt.datetime(2026, 12, 10, 12, tzinfo=dt.UTC)


def test_nothing_missing_is_not_stale():
    assert not image_is_stale(None, NOW)


def test_a_commit_missing_for_23_hours_is_not_stale():
    assert not image_is_stale(NOW - dt.timedelta(hours=23), NOW)


def test_a_commit_missing_for_25_hours_is_stale():
    assert image_is_stale(NOW - dt.timedelta(hours=25), NOW)
