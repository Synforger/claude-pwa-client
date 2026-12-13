"""Takes the rows of a tier out of the operator's screen when the tier is closed, and puts them back when it is opened again. The
client's closing of a tier (the folder moved to `_archive`) calls these two functions in the backend's own process; there is no
HTTP mouth. Every declared book is looked through: the rows the tier or a tier below it owns, and everything under them, standing
rows included, are marked `hidden_at` with the tier's id in `hidden_by_tier` (`store/tier_close_rows.py`). A row's state is not
changed and a row hidden before is not touched, so opening the tier clears only the rows its own closing hid. A row outside
the tier that the tier is assigned stays shown; its number is only returned. Before a book is marked, the day's copy of its file
is made when the day has none. The log holds counts and row numbers, never a title. Called by the client's closing of a tier.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from backend._common.errors import raise_error
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import deck_wake
from backend.deck.doors.open_books import database_of
from backend.deck.doors.tier_id import split_tier_id
from backend.deck.store import tier_close_rows
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.daily_backup import copy_path, take_daily_copy
from backend.deck.store.deck_database import DeckDatabase

logger = logging.getLogger(__name__)


def close_tier_book(tier_id: str, *, dry_run: bool = False) -> dict[str, Any]:
    """Hide the rows of the tier `tier_id` (`<agent>:<tier>`) in every declared book. With `dry_run` nothing is written.
    → `{"hidden": rows hidden, "permanent": how many of them are standing rows, "assigned_elsewhere": ["<book>#<number>", ...]}`.
    Raises a 400 for a text that is not a tier id."""
    _check_tier_id(tier_id)
    hidden = permanent = 0
    elsewhere: list[str] = []
    for book, database in _open_books():
        elsewhere.extend(f"{book.name}#{number}" for number in tier_close_rows.assigned_elsewhere(database, tier_id))
        if dry_run:
            found = tier_close_rows.rows_to_hide(database, tier_id)
        else:
            if not tier_close_rows.rows_to_hide(database, tier_id).ids:
                continue
            _copy_first(database)
            found = tier_close_rows.hide_tier_rows(database, tier_id)
            deck_wake.changed(book.name)
            logger.warning("deck tier closed: book=%s tier=%s count=%d ids=%s", book.name, tier_id, len(found.ids), list(found.ids))
        hidden += len(found.ids)
        permanent += found.permanent_count
    return {"hidden": hidden, "permanent": permanent, "assigned_elsewhere": elsewhere}


def reopen_tier_book(tier_id: str, *, dry_run: bool = False) -> dict[str, Any]:
    """Bring back the rows the closing of exactly the tier `tier_id` hid, in every declared book. With `dry_run` nothing is written.
    → `{"restored": rows restored}`. Raises a 400 for a text that is not a tier id."""
    _check_tier_id(tier_id)
    restored = 0
    for book, database in _open_books():
        if dry_run:
            restored += tier_close_rows.rows_to_restore(database, tier_id)
            continue
        if not tier_close_rows.rows_to_restore(database, tier_id):
            continue
        _copy_first(database)
        count = tier_close_rows.restore_tier_rows(database, tier_id)
        deck_wake.changed(book.name)
        logger.warning("deck tier reopened: book=%s tier=%s count=%d", book.name, tier_id, count)
        restored += count
    return {"restored": restored}


def _check_tier_id(tier_id: str) -> None:
    if split_tier_id(tier_id) is None:
        raise_error(400, "invalid_tier_id", "tier_id は <agent>:<tier> の形で指定してください")


def _open_books() -> list[tuple[BookDeclaration, DeckDatabase]]:
    """Every declared book whose file is there, with its open database."""
    return [(book, database_of(book)) for book in read_declarations().books if book.database_file.is_file()]


def _copy_first(database: DeckDatabase) -> None:
    """Make the day's copy of the file when the day has none (a copy made earlier today already holds the rows)."""
    path = Path(database.path)
    if not copy_path(path, database.today()).is_file():
        take_daily_copy(path, database.today())
