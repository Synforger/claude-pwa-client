"""The standing rows of a tab (the daily errands goal, its project, its waiting task), made the first time a tab calls a book in
this backend's run. The file is asked once for each (book, tier): `ensure_standing_rows` finds the rows again by key, so a
restart that asks once more makes nothing twice. Used by `routes/deck.py`.
"""
from __future__ import annotations

import threading
from pathlib import Path

from backend.deck.doors.caller import Caller
from backend.deck.doors.tier_id import standing_name
from backend.deck.service import permanent_service
from backend.deck.store.deck_database import DeckDatabase

_lock = threading.Lock()
_ensured: set[tuple[Path, str]] = set()


def ensure_once(database: DeckDatabase, caller: Caller) -> None:
    """Make the caller's tier's standing rows in the book, when this run has not asked for them yet."""
    key = (Path(database.path), caller.tier_id)
    with _lock:
        if key in _ensured:
            return
        permanent_service.ensure_standing_rows(database, caller.writer, tab_name=standing_name(caller.tier_id),
                                               tier_id=caller.tier_id)
        _ensured.add(key)


def forget_all() -> None:
    """Forget what was ensured (between tests)."""
    with _lock:
        _ensured.clear()
