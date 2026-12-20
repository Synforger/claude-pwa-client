"""Reads and rewrites the record of the calls a hook stopped while the machine was above the load line (C,
`$AGENT_PLATFORM_ROOT/state/platform/load-blocked.jsonl`), for the load watch (`load_watch.py`). Which rows are woken
and which are dropped is `blocked_rows.py`.

The agents' hook adds a row with the file locked (`fcntl.flock(LOCK_EX)` on the file itself, opened to append). The
watch takes the same lock before it reads the file and holds it until it has rewritten it, so a row the hook adds
meanwhile waits for the lock and lands after the rewrite instead of being lost. The rewrite is in place (the same
file, emptied and written again), not a new file moved over it: the hook may already hold the old file open, and a
row it appends there would be lost with that file.
"""
from __future__ import annotations

import fcntl
import json
from collections.abc import Callable
from pathlib import Path

from backend.machine_load.blocked_rows import BlockedSplit, split_rows
from backend.machine_load.line_config import platform_root

#: The record of stopped calls, from the platform root
BLOCKED_FILE = Path("state/platform/load-blocked.jsonl")


def blocked_path(root: Path | None = None) -> Path | None:
    """The record under `root` (`$AGENT_PLATFORM_ROOT` when it is not given); None without a platform root."""
    root = root if root is not None else platform_root()
    return None if root is None else root / BLOCKED_FILE


def take_blocked(is_tab: Callable[[str], bool], *, root: Path | None = None) -> BlockedSplit | None:
    """Take the rows of the next tab to wake out of the record, and drop the rows nobody can be woken for (see
    `blocked_rows.py`). → what was taken and dropped; None when there is no record. Raises `OSError` when the record
    exists but cannot be read or written."""
    path = blocked_path(root)
    if path is None:
        return None
    try:
        handle = open(path, "r+", encoding="utf-8")
    except FileNotFoundError:
        return None
    with handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        split = split_rows(handle.read().splitlines(), is_tab)
        if split.taken or split.dropped_count:
            handle.seek(0)
            handle.truncate()
            handle.write("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in split.kept))
            handle.flush()
    return split


def put_back_blocked(rows: tuple[dict, ...], *, root: Path | None = None) -> None:
    """Add `rows` to the record again (a wake that did not reach its tab), with the lock the hook takes. Does nothing
    without a platform root. Raises `OSError` when the record cannot be written."""
    path = blocked_path(root)
    if path is None or not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        handle.write("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
