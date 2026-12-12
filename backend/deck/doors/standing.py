"""The standing rows of a tab (the daily errands goal, its project, its waiting task), made when the tab is placed in the list
(`ensure_for_new_tab`, started in the background) or, for a tab the operator opened by hand, the first time it calls a book
in this backend's run (`ensure_once`). The file is asked once for each (book, tier): `ensure_standing_rows` finds the rows
again by key, so a second ask, and a restart that asks once more, make nothing twice. Used by `routes/deck.py` and
`tier_tabs/tier_tabs.py`.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path

from backend.deck.doors.book_access import default_book_name
from backend.deck.doors.caller import Caller, caller_of
from backend.deck.doors.open_books import database_of
from backend.deck.doors.tier_id import standing_name
from backend.deck.refused import Refused
from backend.deck.service import permanent_service
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase

logger = logging.getLogger(__name__)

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


def ensure_for_new_tab(tab_id: str) -> threading.Thread:
    """Make the standing rows of the tier of the tab `tab_id` in its default book, in the background, so that placing the tab
    does not wait for the book. Whatever goes wrong (no such book, a book that cannot be opened, a refusal of the rules) is
    written to the log and stops there. → the thread (the caller need not wait for it)."""
    thread = threading.Thread(target=_ensure_for_tab, args=(tab_id,), name=f"deck-standing-{tab_id}", daemon=True)
    thread.start()
    return thread


def _ensure_for_tab(tab_id: str) -> None:
    try:
        caller = caller_of(tab_id)
        book = read_declarations().find(default_book_name(caller))
        if book is None:
            logger.info("deck standing rows not made: no default book for tab=%s tier=%s", tab_id, caller.tier_id)
            return
        ensure_once(database_of(book), caller)
    except Refused as error:
        logger.warning("deck standing rows refused tab=%s: %s", tab_id, error)
    except Exception:
        logger.exception("deck standing rows not made tab=%s", tab_id)


def forget_all() -> None:
    """Forget what was ensured (between tests)."""
    with _lock:
        _ensured.clear()
