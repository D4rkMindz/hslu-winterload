import subprocess

import pytest

from winterload.repository import factory


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    monkeypatch.setattr(factory.settings, "git_sha", "local")
    monkeypatch.setattr(factory, "PROJECT_ROOT", tmp_path)
    # Keeps git from finding a repository above tmp_path.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    return tmp_path


def _git(folder, *args):
    command = ["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.com",
               "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


def _commit(folder):
    _git(folder, "init")
    (folder / "file.txt").write_text("one")
    _git(folder, "add", "file.txt")
    _git(folder, "commit", "-m", "one")
    return _git(folder, "rev-parse", "HEAD")


def test_the_image_commit_wins(checkout, monkeypatch):
    monkeypatch.setattr(factory.settings, "git_sha", "abc123")
    assert factory.code_version() == "abc123"


def test_a_clean_checkout_is_its_head(checkout):
    head = _commit(checkout)
    assert factory.code_version() == head


def test_a_changed_tracked_file_marks_the_head_dirty(checkout):
    head = _commit(checkout)
    (checkout / "file.txt").write_text("two")
    assert factory.code_version() == f"{head}-dirty"


def test_without_a_git_repository_the_version_is_local(checkout):
    assert factory.code_version() == "local"
