import logging

from winterload.config import LOG_FORMAT
from winterload.log_format import kestra_outputs
from winterload.pipeline.base import Pipeline


def skip_check(logger: logging.Logger, message: str, *args: object) -> None:
    """Logs a check that could not run as a WARNING. Under Kestra it also sets the task output `skipped`, which makes
    the `skipped_check` task of daily_monitoring and weekly_training end the execution in WARNING instead of green."""
    logger.warning(message, *args)
    if LOG_FORMAT == "kestra":
        print(kestra_outputs({"skipped": message % args}), flush=True)


class MonitoringPipeline(Pipeline):
    order: int = 400


def main() -> None:
    MonitoringPipeline.run_all()
