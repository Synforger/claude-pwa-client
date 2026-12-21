"""Read and keep the view of a page: the one saved, and a new one in its place. The operator's screen is the only writer, so nothing here is judged beyond what a view may
hold (`rules/view_rules.py`). Used by `doors/view_door.py`.
"""
from __future__ import annotations

from typing import Any, Mapping

from backend.deck.rules.view_rules import view_from_fields
from backend.deck.store import view_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.view import View


def saved_view(database: DeckDatabase, page_key: str) -> View | None:
    """The view saved for the page, `None` when none is."""
    with database.reading() as connection:
        return view_rows.get(connection, page_key)


def save_view(database: DeckDatabase, page_key: str, fields: Mapping[str, Any]) -> View:
    """Keep the view the fields make for the page, in place of the one kept before. Raises `Refused` when a field cannot be kept; nothing is written then."""
    view = view_from_fields(page_key, fields)
    with database.transaction() as connection:
        view_rows.put(connection, view, database.now())
    return view
