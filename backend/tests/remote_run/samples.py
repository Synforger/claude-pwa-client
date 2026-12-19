"""The stage the tests of the remote runs share: a platform root with the list of repositories, a bare repository that stands for
the pushed side, a deployed clone of it, and the folder the runs keep their states in, all under the test's own folder. Git is the
real one; nothing leaves the machine. A test file takes the fixture with
`from backend.tests.remote_run.samples import platform  # noqa: F401`.

The bare repository with its first commit is made once for the whole run and copied for each test, so that a test starts with two
`git clone`s and not a dozen git commands. A test that runs git for real carries `GIT_TEST_TIMEOUT_SEC`: the limit of the other
tests is three times their slowest, and a run is several git commands on a machine that other work shares.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

from backend._common import paths

REPO_NAME = "proj"
#: The clone's place under the platform root, as the list of repositories gives it
CLONE_PATH = "tools/proj"
#: The limit of a test that runs git for real (the limit of the other tests is in `pytest.ini`)
GIT_TEST_TIMEOUT_SEC = 30
#: Who makes the commits of the tests, and no configuration of the person who runs them
GIT_ENVIRONMENT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t",
                   "GIT_COMMITTER_EMAIL": "t@example.test", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}


#: A guard command that stands for the real one: it writes what it was given to the file named by its second word, and then does
#: what its first word says. It is not the guard of this machine, which no test calls.
FAKE_GUARD = """import json, os, sys, time
mode, record = sys.argv[1], sys.argv[2]
with open(record, "w") as file:
    json.dump({"stdin": sys.stdin.read(), "work_folder": os.environ.get("GUARD_WORK_FOLDER")}, file)
if mode == "allow-json":
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse"}}))
elif mode == "deny":
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": "no run here"}}))
elif mode == "exit-2":
    print("first line", file=sys.stderr)
    print("the reason", file=sys.stderr)
    sys.exit(2)
elif mode == "updated-input":
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {"command": "true"}}}))
elif mode == "exit-1":
    print("broken", file=sys.stderr)
    sys.exit(1)
elif mode == "garbage":
    print("this is not json")
elif mode == "wait":
    time.sleep(60)
"""


def fake_guard(folder: Path, mode: str) -> tuple[list[str], Path]:
    """The words of a guard command that behaves as `mode` (`FAKE_GUARD`), and the file in which it writes what it was given."""
    script, record = folder / "fake_guard.py", folder / f"guard-{mode}.json"
    script.write_text(FAKE_GUARD, encoding="utf-8")
    return [sys.executable, str(script), mode, str(record)], record


def git(folder: Path, *words: str) -> str:
    done = subprocess.run(["git", "-C", str(folder), *words], capture_output=True, text=True, check=True,
                          env={**os.environ, **GIT_ENVIRONMENT})
    return done.stdout.strip()


def _clone(origin: Path, folder: Path) -> None:
    subprocess.run(["git", "clone", "-q", str(origin), str(folder)], check=True, env={**os.environ, **GIT_ENVIRONMENT})


@dataclass
class Platform:
    """The folders of one test: `clone` is the deployed copy a run fetches into, `pusher` is where commits are made and pushed, and
    `head` is the commit that was pushed last,
    and `check` is a guard command that lets every run go."""

    root: Path
    origin: Path
    clone: Path
    pusher: Path
    head: str
    check: list[str]

    def push(self, files: dict[str, str]) -> str:
        """Commit `files` (name → text) in the pusher and push them to the origin. → the full name of the commit."""
        for name, text in files.items():
            (self.pusher / name).parent.mkdir(parents=True, exist_ok=True)
            (self.pusher / name).write_text(text, encoding="utf-8")
        git(self.pusher, "add", "-A")
        git(self.pusher, "commit", "-q", "-m", "test commit")
        git(self.pusher, "push", "-q", "origin", "HEAD:refs/heads/main")
        self.head = git(self.pusher, "rev-parse", "HEAD")
        return self.head


@pytest.fixture(scope="session")
def _seed(tmp_path_factory) -> tuple[Path, str]:
    """A bare repository with one commit on `main`, and that commit's name."""
    folder = tmp_path_factory.mktemp("remote-run-seed")
    origin, pusher = folder / "origin.git", folder / "pusher"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(pusher)], check=True)
    git(pusher, "remote", "add", "origin", str(origin))
    (pusher / "README.md").write_text("first\n", encoding="utf-8")
    git(pusher, "add", "-A")
    git(pusher, "commit", "-q", "-m", "first")
    git(pusher, "push", "-q", "origin", "HEAD:refs/heads/main")
    return origin, git(pusher, "rev-parse", "HEAD")


@pytest.fixture
def platform(monkeypatch, tmp_path, _seed) -> Platform:
    """A platform root whose list names `proj`, with one commit pushed and cloned."""
    for name, value in GIT_ENVIRONMENT.items():
        monkeypatch.setenv(name, value)
    root = tmp_path / "root"
    origin, pusher, clone = tmp_path / "origin.git", tmp_path / "pusher", root / CLONE_PATH
    shutil.copytree(_seed[0], origin)
    clone.parent.mkdir(parents=True)
    _clone(origin, clone)
    _clone(origin, pusher)
    (root / "manifest").mkdir()
    (root / "manifest" / "repos.toml").write_text(f'[[repo]]\nname = "{REPO_NAME}"\npath = "{CLONE_PATH}"\n', encoding="utf-8")
    monkeypatch.setattr(paths, "PLATFORM_ROOT", root)
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    return Platform(root, origin, clone, pusher, _seed[1], fake_guard(tmp_path, "allow-empty")[0])
