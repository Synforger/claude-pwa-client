"""Keep what the push to the operator's device has told, in the book: the keys marked, and marking more. Nothing here sends;
the door that looks (`doors/push_look.py`) decides what is new and marks it after it was sent. Used by `doors/push_look.py`.
"""
from __future__ import annotations

from typing import Iterable

from backend.deck.store import push_mark_rows
from backend.deck.store.deck_database import DeckDatabase


def marked_keys(database: DeckDatabase) -> set[str]:
    """The keys already told."""
    with database.reading() as connection:
        return push_mark_rows.list_keys(connection)


def keep_marks(database: DeckDatabase, keys: Iterable[str]) -> None:
    """Mark the keys as told, now."""
    now = database.now()
    with database.transaction() as connection:
        push_mark_rows.add_all(connection, keys, now)
