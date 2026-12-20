"""Where a tier's folder is: in its place, already set aside in the parent's `_archive/`, or nowhere. Called by `close_sequence`.

A closing asks the guard's script to move the folder only when there is one to move (`PRESENT`). A folder that is in the
`_archive/` already, or that is not there at all, has nothing to move: the guard would refuse it ("not a folder", "already
there"), and the tab and the rows of that tier could never be closed. A folder that exists in any form (a link too) is `PRESENT`,
so the guard keeps judging everything it can judge.
"""
from __future__ import annotations

import os
from pathlib import Path

PRESENT = "present"
ARCHIVED = "archived"
MISSING = "missing"
#: The folder of a folder of tiers that holds the tiers set aside (the guard's `_archive`)
ARCHIVE_FOLDER = "_archive"


def folder_state(folder: Path) -> str:
    """`PRESENT` when `folder` exists, `ARCHIVED` when it does not but the same tier is in the `_archive/` beside it, else `MISSING`."""
    if os.path.lexists(folder):
        return PRESENT
    if os.path.lexists(folder.parent / ARCHIVE_FOLDER / folder.name):
        return ARCHIVED
    return MISSING


def is_move_skipped(state: str) -> bool:
    """Whether a tier whose folder is in `state` is closed without the guard's move."""
    return state != PRESENT
