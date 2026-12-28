"""Checks that the running image is not behind main, MS3 review B2: from 19.11. to 03.12.2026 the server ran an old
image and nobody noticed. A stale image ends the execution in WARNING (skip_check). This stage never stops monitoring.
"""

import datetime as dt

import requests

from winterload.config import settings
from winterload.forecast.lifecycle.image_age import image_is_stale
from winterload.pipeline.monitoring import MonitoringPipeline, skip_check
from winterload.source.github import GitHubRepository


class ImageCheckPipeline(MonitoringPipeline):
    name = "image_check"
    # Before retrain_monitor (410), so a failing retrain can't hide a stale image.
    order: int = 405

    def run(self, *args: object, **kwargs: object) -> None:
        if settings.git_sha == "local":
            self.logger.info("IMAGE CHECK: local image, nothing to compare")
            return
        try:
            missing = GitHubRepository().oldest_commit_missing_in(settings.git_sha)
            stale = image_is_stale(missing[1] if missing else None, dt.datetime.now(dt.UTC))
        # KeyError, TypeError, ValueError: an answer in another shape must not stop the stages after this one
        except (requests.RequestException, KeyError, TypeError, ValueError) as error:
            self.logger.warning("IMAGE CHECK: could not ask GitHub which commits this image lacks: %s", error)
            return
        if stale:
            missing_sha, missing_time = missing
            skip_check(self.logger, "IMAGE CHECK: this image is %s and lacks %s, which has been on main since %s. Did "
                       "CI or the image publishing fail?", settings.git_sha, missing_sha, missing_time.isoformat())
