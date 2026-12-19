"""Chooses which rows of the record of stopped calls (C, `blocked_store.py`) the load watch wakes now and which it
drops, for `blocked_store.take_blocked`. Touches no file.

A row is one call a hook stopped while the machine was above the load line:
`{"at", "session_id", "tab", "cwd", "command"}`; a row a tab added to be woken (`tabs load-wait`) has the same fields
with `"kind": "wait"` and its sentence in `command`. Once the machine is back under the line the watch wakes one tab at a
time, the tab of the oldest row first, with all its rows at once (a tab stopped three times is woken once). A row
whose `tab` is null, names a tab that no longer exists or cannot be read is dropped without a wake: there is nobody to
wake.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

#: The `kind` of a row a tab added to be woken (`backend/cli/load_wait.py`); a row a hook adds has none
WAIT_KIND = "wait"


@dataclass(frozen=True)
class BlockedSplit:
    """What becomes of the rows: the tab woken now (None when no row names a tab to wake), its rows, the rows kept
    for a later wake and how many rows were dropped without a wake."""
    tab: str | None
    taken: tuple[dict, ...]
    kept: tuple[dict, ...]
    dropped_count: int


def split_rows(lines: list[str], is_tab: Callable[[str], bool]) -> BlockedSplit:
    """Split the file's `lines` (see the module docstring); `is_tab` says whether a tab id names a tab that exists."""
    rows, dropped_count = [], 0
    for line in lines:
        if not line.strip():
            continue
        row = _row_of(line)
        if row is None or not isinstance(row.get("tab"), str) or not is_tab(row["tab"]):
            dropped_count += 1
            continue
        rows.append(row)
    if not rows:
        return BlockedSplit(tab=None, taken=(), kept=(), dropped_count=dropped_count)
    tab = rows[0]["tab"]
    return BlockedSplit(tab=tab, taken=tuple(row for row in rows if row["tab"] == tab),
                        kept=tuple(row for row in rows if row["tab"] != tab), dropped_count=dropped_count)


def _row_of(line: str) -> dict | None:
    """The row a line holds, None when it is not a JSON object."""
    try:
        row = json.loads(line)
    except ValueError:
        return None
    return row if isinstance(row, dict) else None
