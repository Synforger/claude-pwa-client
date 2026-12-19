"""The stage the tests of the remote runs share: a platform root with the list of repositories, a bare repository that stands for
the pushed side, a deployed clone of it, and the folder the runs keep their states in, all under the test's own folder. Git is the
real one; nothing leaves the machine. A test file takes the fixture with
`from backend.tests.remote_run.samples import platform  # noqa: F401`.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from backend._common import paths

REPO_NAME = "proj"
#: The clone's place under the platform root, as the list of repositories gives it
CLONE_PATH = "tools/proj"


def git(folder: Path, *words: str) -> str:
    done = subprocess.run(["git", "-C", str(folder), *words], capture_output=True, text=True, check=True)
    return done.stdout.strip()


@dataclass
class Platform:
    """The folders of one test: `clone` is the deployed copy a run fetches into, `pusher` is where commits are made and pushed."""

    root: Path
    origin: Path
    clone: Path
    pusher: Path

    def push(self, files: dict[str, str]) -> str:
        """Commit `files` (name → text) in the pusher and push them to the origin. → the full name of the commit."""
        for name, text in files.items():
            (self.pusher / name).parent.mkdir(parents=True, exist_ok=True)
            (self.pusher / name).write_text(text, encoding="utf-8")
        git(self.pusher, "add", "-A")
        git(self.pusher, "commit", "-q", "-m", "test commit")
        git(self.pusher, "push", "-q", "origin", "HEAD:refs/heads/main")
        return git(self.pusher, "rev-parse", "HEAD")


@pytest.fixture
def platform(monkeypatch, tmp_path) -> Platform:
    """A platform root whose list names `proj`, with one commit pushed and cloned."""
    for name, value in (("GIT_AUTHOR_NAME", "t"), ("GIT_AUTHOR_EMAIL", "t@example.test"), ("GIT_COMMITTER_NAME", "t"),
                        ("GIT_COMMITTER_EMAIL", "t@example.test"), ("GIT_CONFIG_GLOBAL", "/dev/null"), ("GIT_CONFIG_SYSTEM", "/dev/null")):
        monkeypatch.setenv(name, value)
    root = tmp_path / "root"
    origin, pusher, clone = tmp_path / "origin.git", tmp_path / "pusher", root / CLONE_PATH
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(pusher)], check=True)
    git(pusher, "remote", "add", "origin", str(origin))
    stage = Platform(root, origin, clone, pusher)
    stage.push({"README.md": "first\n"})
    clone.parent.mkdir(parents=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(clone)], check=True)
    (root / "manifest").mkdir()
    (root / "manifest" / "repos.toml").write_text(f'[[repo]]\nname = "{REPO_NAME}"\npath = "{CLONE_PATH}"\n', encoding="utf-8")
    monkeypatch.setattr(paths, "PLATFORM_ROOT", root)
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    return stage
