"""The text copy of a Deck file kept in a git of its own beside the day's copies: `backups/deck.sql` (SQLite's `iterdump` of
the day's copy, the same lines in the same order for the same data) committed as "daily copy <date>" to the git in `backups/`.
The git is local only (no remote, never pushed) and its history is never removed. Used by `daily_backup.take_daily_copy`
after the day's copy is in place; a git that cannot be made or used is a warning, never a stop.
"""
from __future__ import annotations

import logging
import os
import sqlite3
import subprocess
from datetime import date
from pathlib import Path

logger = logging.getLogger(__name__)

TEXT_COPY_NAME = "deck.sql"
GIT_USER_NAME = "deck-backup"
GIT_USER_EMAIL = "deck-backup@localhost"
GIT_TIMEOUT_SECONDS = 60
# Commands run with these so no hook, signing or inherited git setting of the machine can stop or change the commit.
_GIT_SAFE_OPTIONS = ("-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false")


def commit_daily_copy(copy_file: Path, day: date) -> bool:
    """Write the text copy of `copy_file` beside it and commit it as "daily copy <day>" in the git of that folder (made when
    the folder is no git yet). Nothing is committed when the text is what the last commit holds. → True when a commit was made;
    False when nothing was to commit or the git could not be used (a warning line tells which)."""
    folder = copy_file.parent
    try:
        text = _dump_text(copy_file)
        if not _is_own_repository(folder):
            return False
        (folder / TEXT_COPY_NAME).write_text(text, encoding="utf-8")
        _git(folder, "add", "--", TEXT_COPY_NAME)
        if _git(folder, "diff", "--cached", "--quiet", check=False).returncode == 0:
            return False
        _git(folder, *_GIT_SAFE_OPTIONS, "commit", "-m", f"daily copy {day.isoformat()}", "--", TEXT_COPY_NAME)
    except (OSError, sqlite3.Error, subprocess.SubprocessError) as error:
        logger.warning("deck backup: the text copy was not committed (folder=%s, error=%s)", folder, type(error).__name__)
        return False
    return True


def _dump_text(copy_file: Path) -> str:
    connection = sqlite3.connect(f"{copy_file.resolve().as_uri()}?mode=ro", uri=True)
    try:
        return "".join(f"{line}\n" for line in connection.iterdump())
    finally:
        connection.close()


def _is_own_repository(folder: Path) -> bool:
    """Make `folder` a git when it is in none. → False (with a warning) when it lies inside another git's working tree."""
    top = _git(folder, "rev-parse", "--show-toplevel", check=False)
    if top.returncode == 0:
        if Path(top.stdout.strip()).resolve() == folder.resolve():
            return True
        logger.warning("deck backup: the copies lie inside another git's working tree, so no git is made (folder=%s)", folder)
        return False
    _git(folder, "init", "--quiet")
    _git(folder, "config", "user.name", GIT_USER_NAME)
    _git(folder, "config", "user.email", GIT_USER_EMAIL)
    return True


def _git(folder: Path, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    environment = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    return subprocess.run(
        ["git", *arguments], cwd=folder, env=environment, capture_output=True, text=True,
        timeout=GIT_TIMEOUT_SECONDS, check=check,
    )
