"""Asks GitHub which commits on main a given commit lacks, so the image check can tell whether the running image lags
behind. The repository is public, so no token.
"""

import datetime as dt

import requests


class GitHubRepository:
    COMPARE_URL = "https://api.github.com/repos/D4rkMindz/hslu-winterload/compare"

    def oldest_commit_missing_in(self, sha: str) -> tuple[str, dt.datetime] | None:
        """SHA and committer date of the oldest commit on main that `sha` does not contain, or None if it contains
        all."""
        response = requests.get(f"{self.COMPARE_URL}/{sha}...main", headers={"Accept": "application/vnd.github+json"},
                                timeout=10)
        response.raise_for_status()
        commits = response.json()["commits"]
        if not commits:
            return None
        return commits[0]["sha"], dt.datetime.fromisoformat(commits[0]["commit"]["committer"]["date"])
