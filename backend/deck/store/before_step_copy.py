"""The copy of a Deck file taken before it takes steps of the tables, so that a step that cannot be undone (the one that divides
the amounts, say) leaves a way back: `backups/<file name>.before-step-<the next version>.sqlite` in the folder of the file, made with
SQLite's own backup (a consistent copy from a second read-only connection) under a temporary name and put in place whole. A copy that is
already there is kept as it is (it holds the file as it was before that step, and a later look must not replace it). The days' copies
(`store/daily_backup.py`) remove only names that are a date, so this one stays. A file with no step taken yet holds nothing to keep and
is not copied. Used by `store/deck_database.py`.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from backend.deck.store.daily_backup import BACKUP_FOLDER
from backend.deck.store.migrations import MigrationStopped


def copy_path(database_path: Path, next_version: int) -> Path:
    return database_path.parent / BACKUP_FOLDER / f"{database_path.name}.before-step-{next_version}.sqlite"


def take_before_step_copy(database_path: Path, next_version: int) -> Path | None:
    """Copy the file as it is before step `next_version`. → the path of the copy made, None when there was one already. Raises
    `MigrationStopped` when the copy cannot be written: a step that cannot be undone is not taken without one."""
    target = copy_path(database_path, next_version)
    if target.is_file():
        return None
    temporary = target.with_suffix(".sqlite.tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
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
    except (OSError, sqlite3.Error) as error:
        _remove_quietly(temporary)
        raise MigrationStopped(f"the copy before step {next_version} cannot be written to {target} ({error}); nothing was changed") from error
    return target


def _remove_quietly(path: Path) -> None:
    """Remove a half-written copy; a path that cannot even be looked at (its folder is no folder) is the reason already being reported."""
    try:
        path.unlink(missing_ok=True)
    except OSError:
        # benign: the path cannot be looked at because its folder is no folder; the caller raises the reason that made it so.
        pass
