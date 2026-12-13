"""The files `cpc retier` changes: the copy taken of each before anything is written, the write, and the way back from
the copies. Called by `retier.py`; the changes are made by `retier_stores.py`, `retier_deck.py` and `retier_plan.py`.

A SQLite book (a Deck book) is changed by its statements in one transaction, copied and put back through SQLite's own
backup (a copy of the file alone would miss what its write-ahead log still holds).
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from backend._common import paths

#: How long the write to a book waits for a lock another process holds
BUSY_TIMEOUT_SEC = 5.0


@dataclass(frozen=True)
class FileChange:
    """One file to change: its new text, its new name, or the statements to run on the SQLite book it is.

    `copy_name` is where its copy goes inside the backup folder; None is a file that must not leave the folder it is in
    (= a ticket file of a boundary), whose copy stays beside it."""

    path: Path
    copy_name: str | None
    text: str | None = None
    rename_to: Path | None = None
    statements: tuple[tuple[str, tuple[object, ...]], ...] | None = None


def backup(changes: list[FileChange], stamp: str) -> list[tuple[FileChange, Path]]:
    """Copy each file that changes: to `<backups>/retier-<stamp>/<copy_name>`, or to `_backups/retier-<stamp>/` beside it.
    → each change with its copy. Raises `OSError` when a copy cannot be taken (= nothing has been written yet)."""
    copies = []
    for change in changes:
        if change.copy_name is None:
            target = change.path.parent / "_backups" / f"retier-{stamp}" / change.path.name
        else:
            target = paths.BACKUPS_DIR / f"retier-{stamp}" / change.copy_name
        target.parent.mkdir(parents=True, exist_ok=True)
        if change.statements is not None:
            _copy_book(change.path, target)
        else:
            shutil.copy2(change.path, target)
        copies.append((change, target))
    return copies


def apply(changes: list[FileChange]) -> None:
    """Make each change."""
    for change in changes:
        if change.statements is not None:
            _run_statements(change.path, change.statements)
        elif change.rename_to is not None:
            os.replace(change.path, change.rename_to)
        else:
            _replace(change.path, (change.text or "").encode("utf-8"))


def restore(copies: list[tuple[FileChange, Path]]) -> int:
    """Put every file back as its copy has it, going on past one that cannot be. → how many could not be put back."""
    failed = 0
    for change, copy in copies:
        try:
            if change.statements is not None:
                _copy_book(copy, change.path)
            elif change.rename_to is not None:
                if change.path.exists():
                    continue
                os.replace(change.rename_to, change.path)
            elif change.path.read_bytes() != copy.read_bytes():
                _replace(change.path, copy.read_bytes())
        except (OSError, sqlite3.Error):
            failed += 1
    return failed


def _replace(path: Path, content: bytes) -> None:
    """Write `content` over the file through a scratch file and a rename, keeping its mode; a link is written through."""
    real = path.resolve()
    handle, scratch = tempfile.mkstemp(dir=real.parent, prefix=f".{real.name}.", suffix=".retier.tmp")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(content)
        os.chmod(scratch, real.stat().st_mode & 0o777)
        os.replace(scratch, real)
    except BaseException:
        Path(scratch).unlink(missing_ok=True)
        raise


def _copy_book(source: Path, target: Path) -> None:
    """Copy the SQLite book `source` over `target` with SQLite's backup, so that what its log holds goes with it."""
    with closing(sqlite3.connect(source)) as reading, closing(sqlite3.connect(target)) as writing:
        reading.backup(writing)


def _run_statements(path: Path, statements: tuple[tuple[str, tuple[object, ...]], ...]) -> None:
    """Run `statements` on the book `path` in one transaction: all of them, or none."""
    with closing(sqlite3.connect(path, timeout=BUSY_TIMEOUT_SEC, isolation_level=None)) as connection:
        connection.execute("BEGIN IMMEDIATE")
        try:
            for sql, values in statements:
                connection.execute(sql, values)
        except BaseException:
            connection.execute("ROLLBACK")
            raise
        connection.execute("COMMIT")
