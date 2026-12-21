"""The door of the saved views: which book a page key belongs to, the view of a page as the screen reads it, and keeping the view the operator saved. The screen is the only
caller (`routes/deck_operator.py`). A page of a row is kept only for a row that is in the book.
"""
from __future__ import annotations

from typing import Any, Mapping

from backend.deck.refused import Refused
from backend.deck.rules.view_rules import default_view, split_page_key
from backend.deck.service import read_service, view_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.view import View


def book_of_page(page_key: str) -> str:
    """The name of the book a page key belongs to. Raises `Refused` (`invalid_view:page_key`) for a key that is neither `book:<book>` nor `item:<book>:<id>`."""
    named = split_page_key(page_key)
    if named is None:
        raise Refused(["invalid_view:page_key"])
    return named[0]


def read_page_view(database: DeckDatabase, page_key: str) -> dict[str, Any]:
    """The view of the page as the screen reads it: the saved one, else the default (`saved` says which)."""
    saved = view_service.saved_view(database, page_key)
    return view_json(saved or default_view(page_key), saved is not None)


def save_page_view(database: DeckDatabase, page_key: str, fields: Mapping[str, Any]) -> dict[str, Any]:
    """Keep the view the fields make for the page and answer it. Raises `Refused`: `not_found` for the page of a row that is not in the book, `invalid_view:<field>` for a field that cannot be kept."""
    named = split_page_key(page_key)
    if named is None:
        raise Refused(["invalid_view:page_key"])
    if named[1] is not None and read_service.get_item(database, named[1]) is None:
        raise Refused(["not_found"])
    return view_json(view_service.save_view(database, page_key, fields), True)


def view_json(view: View, saved: bool) -> dict[str, Any]:
    """The view as the screen reads and writes it."""
    return {"page_key": view.page_key, "kind": view.kind.value, "filters": {name: list(chosen) for name, chosen in view.filters.items()},
            "sort": [{"column": key.column, "direction": key.direction} for key in view.sort], "group": view.group,
            "hidden_columns": list(view.hidden_columns), "closed_mode": view.closed_mode.value, "show_requests": view.show_requests,
            "show_provisional": view.show_provisional, "show_cancelled": view.show_cancelled, "open_levels": dict(view.open_levels),
            "requests_as_cards": view.requests_as_cards, "saved": saved}
