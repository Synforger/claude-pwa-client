"""The day's copy of a Deck file: `backups/<date>.sqlite` in the folder of the file, made with SQLite's own backup (a
consistent copy while the file is in use, from a second read-only connection), written under a temporary name and put in
place whole, and its text copy committed to a git of the folder (`backup_git.py`). Copies older than `BACKUP_KEEP_DAYS` days
are removed (the git's history stays); nothing else in the folder is touched. Used by `loops.py`
(the day's copy) and by the doors that mark many rows at once (`ensure_daily_copy` before they write).
"""
from __future__ import annotations

import os
import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from backend.deck.store.backup_git import commit_daily_copy

# How many days of copies are kept (today's among them).
BACKUP_KEEP_DAYS = 30
BACKUP_FOLDER = "backups"
_COPY_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})\.sqlite$")


def copy_path(database_path: Path, day: date) -> Path:
    return database_path.parent / BACKUP_FOLDER / f"{day.isoformat()}.sqlite"


def take_daily_copy(database_path: Path, day: date) -> Path:
    """Copy the file to the copy of `day` (replacing the one made earlier that day), then remove the copies past the days
    kept. → the path of the copy."""
    target = copy_path(database_path, day)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".sqlite.tmp")
    source = sqlite3.connect(f"{database_path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        destination = sqlite3.connect(str(temporary))
        try:
            source.backup(destination)
        finally:
            destination.close()
    finally:
        source.close()
    os.replace(temporary, target)
    commit_daily_copy(target, day)
    remove_old_copies(target.parent, day)
    return target


def ensure_daily_copy(database_path: Path, day: date) -> Path | None:
    """Make the copy of `day` when the day has none (a copy made earlier that day already holds what was there). → the path of
    the copy made, None when there was one already."""
    if copy_path(database_path, day).is_file():
        return None
    return take_daily_copy(database_path, day)


def remove_old_copies(folder: Path, today: date) -> list[Path]:
    """Remove the copies in `folder` dated before the days kept. → the ones removed."""
    oldest_kept = today - timedelta(days=BACKUP_KEEP_DAYS - 1)
    removed: list[Path] = []
    for path in sorted(folder.iterdir()):
        found = _COPY_NAME.match(path.name)
        if found is None:
            continue
        try:
            dated = date.fromisoformat(found.group(1))
        except ValueError:
            continue
        if dated < oldest_kept:
            path.unlink()
            removed.append(path)
    return removed
