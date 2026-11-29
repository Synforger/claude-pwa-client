"""Which tabs are in the turn of a warm the client typed, so that the turn rings no push and lights no unread mark.

A tab is marked when the warm is typed and unmarked by the `Stop` of that turn, by a prompt that is not a warm (the
operator or a message came in, and the turn is theirs), or after `MARK_SECONDS`. Kept in memory: a restart of the
backend forgets the marks, and a warm's turn then shows like any other. Written by the warm patrol and the hooks; read
by the hooks (`routes/hooks.py`) and the overview stream (`routes/overview.py`).
"""
from __future__ import annotations

import time

# How long a mark holds at most (= a warm's turn takes seconds; a `Stop` that never comes must not keep the next real
# turn quiet).
MARK_SECONDS = 120.0

_marked_at: dict[str, float] = {}


def add(session_id: str, now: float | None = None) -> None:
    """Mark the tab: a warm was typed into it."""
    _marked_at[session_id] = time.time() if now is None else now


def remove(session_id: str) -> float | None:
    """Unmark the tab. → when it was marked (unix seconds), None when it was not or the mark had run out."""
    marked_at = _marked_at.pop(session_id, None)
    return marked_at if marked_at is not None and time.time() - marked_at < MARK_SECONDS else None


def is_marked(session_id: str, now: float | None = None) -> bool:
    """Whether the tab is in the turn of a warm."""
    marked_at = _marked_at.get(session_id)
    return marked_at is not None and (time.time() if now is None else now) - marked_at < MARK_SECONDS
