"""The git side of a run: fetch a commit into a deployed clone and give the run a worktree of its own, then take the worktree away.

Every function blocks on git, so a coroutine hands it to a thread (`asyncio.to_thread`). Only `git fetch` and `git worktree` are
used: the clone's own checkout and branches are never moved. Called by `runner.py`.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from backend.remote_run import request_judgement

#: Where the worktrees of the runs are, beside the clone (`<clone>.worktrees/<folder>/<run>`)
WORKTREES_FOLDER = "remote-run"
#: How long a fetch may take, and a worktree command
FETCH_TIMEOUT_SEC = 120
WORKTREE_TIMEOUT_SEC = 60
#: Lines of git's own words kept in the sentence of a failure
STDERR_LINES = 3


class GitFailed(Exception):
    """A git command did not do what a run needs; the message says which and why."""


def worktree_path(clone: Path, label: str, sha: str) -> Path:
    """Where the worktree of the run `label` at `sha` is."""
    return clone.with_name(f"{clone.name}.worktrees") / WORKTREES_FOLDER / request_judgement.worktree_name(label, sha)


def fetch_and_resolve(clone: Path, ref: str) -> str:
    """Fetch `ref` (a full commit name, or the start of one) from the clone's origin and return the full name of the commit.
    A start of a name cannot be asked of a remote, so all the branches are fetched and the name is read from them."""
    full = len(ref) == request_judgement.FULL_SHA_LENGTH
    _git(clone, ["fetch", "origin", *([ref] if full else [])], FETCH_TIMEOUT_SEC)
    return _git(clone, ["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], WORKTREE_TIMEOUT_SEC).strip()


def add(clone: Path, path: Path, sha: str) -> None:
    """Check `sha` out in a new detached worktree at `path`. A worktree that is already there belongs to a run that is gone
    (the caller has checked that no run of this backend holds it), so it is taken away first."""
    if path.exists():
        remove(clone, path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _git(clone, ["worktree", "add", "--detach", str(path), sha], WORKTREE_TIMEOUT_SEC)


def is_folder_in(path: Path, cwd: str) -> bool:
    """Whether `cwd` (a relative folder) is a folder inside the worktree at `path`, once links are followed: a link in the commit
    must not lead the command out of the worktree."""
    folder = (path / cwd).resolve()
    return folder.is_dir() and folder.is_relative_to(path.resolve())


def remove(clone: Path, path: Path) -> None:
    """Take the worktree at `path` away, whatever state it is in. A worktree whose folder is already gone is forgotten by pruning."""
    there = path.exists()
    _git(clone, ["worktree", "remove", "--force", str(path)], WORKTREE_TIMEOUT_SEC, check=there)
    if not there:
        _git(clone, ["worktree", "prune"], WORKTREE_TIMEOUT_SEC)


def _git(clone: Path, words: list[str], timeout_sec: int, *, check: bool = True) -> str:
    environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    try:
        done = subprocess.run(["git", "-C", str(clone), *words], capture_output=True, text=True, timeout=timeout_sec,
                              env=environment, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitFailed(f"git {words[0]} が動きませんでした: {error}") from None
    if done.returncode != 0 and check:
        reason = " / ".join(done.stderr.strip().splitlines()[-STDERR_LINES:]) or f"終了コード {done.returncode}"
        raise GitFailed(f"git {words[0]} が失敗しました: {reason}")
    return done.stdout
