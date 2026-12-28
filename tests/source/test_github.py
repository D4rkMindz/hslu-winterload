import datetime as dt

import pytest
import requests

from winterload.source.github import GitHubRepository


def _answer(monkeypatch, commits=(), status=200):
    calls = []

    class FakeResponse:
        def raise_for_status(self):
            if status >= 400:
                raise requests.HTTPError(f"{status} error")

        def json(self):
            return {"commits": list(commits)}

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse()

    monkeypatch.setattr("winterload.source.github.requests.get", fake_get)
    return calls


def _commit(sha, date):
    return {"sha": sha, "commit": {"committer": {"date": date}}}


def test_no_missing_commit_gives_none_and_compares_with_main(monkeypatch):
    calls = _answer(monkeypatch)
    assert GitHubRepository().oldest_commit_missing_in("abc123") is None
    (url, kwargs), = calls
    assert url.endswith("/compare/abc123...main")
    assert kwargs["timeout"] > 0


def test_returns_the_first_and_oldest_missing_commit(monkeypatch):
    _answer(monkeypatch, [_commit("old", "2026-12-01T10:00:00Z"), _commit("new", "2026-12-02T10:00:00Z")])
    sha, date = GitHubRepository().oldest_commit_missing_in("abc123")
    assert sha == "old"
    assert date == dt.datetime(2026, 12, 1, 10, tzinfo=dt.UTC)
    assert date.utcoffset() is not None


def test_raises_on_an_http_error(monkeypatch):
    _answer(monkeypatch, status=404)
    with pytest.raises(requests.HTTPError):
        GitHubRepository().oldest_commit_missing_in("abc123")
