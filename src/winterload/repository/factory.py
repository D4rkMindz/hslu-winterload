import subprocess
from typing import TYPE_CHECKING

from fsspec.implementations.local import LocalFileSystem

from winterload.config import PROJECT_ROOT, settings
from winterload.repository.results import ResultRepository
from winterload.storage import get_filesystem

if TYPE_CHECKING:
    from winterload.repository.champion import ChampionRepository


def code_version() -> str:
    """The commit of the running code: GIT_SHA inside an image, else the checkout's HEAD, with `-dirty` when tracked
    files differ from it. `local` if neither is known (MS3 review A2: 124 of 258 runs carried `local`)."""
    if settings.git_sha != "local":
        return settings.git_sha
    git = ["git", "-C", str(PROJECT_ROOT)]
    try:
        head = subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True, text=True, check=True, timeout=5)
        changes = subprocess.run([*git, "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                                 text=True, check=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return "local"
    return head.stdout.strip() + ("-dirty" if changes.stdout.strip() else "")


def champion_repository() -> ChampionRepository:
    # Imported here, so callers of result_repository() don't load MLflow. MLflow pulls in tqdm, which
    # prints a TqdmWarning in every notebook without ipywidgets.
    from winterload.repository.champion import ChampionRepository
    return ChampionRepository(settings.mlflow_tracking_uri, code_version())


def result_repository() -> ResultRepository:
    return ResultRepository(settings.results_path, get_filesystem(settings.results_path))


def evidence_repository() -> ResultRepository:
    """The run evidence, which lives in git under docs/runs."""
    return ResultRepository(str(PROJECT_ROOT / "docs" / "runs"), LocalFileSystem())
