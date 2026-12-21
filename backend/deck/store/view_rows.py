"""Rows of `views`: the view saved for a page, and saving one in its place. Reads and writes the table only; what a view may hold is `rules/view_rules.py`.
Used by `service/view_service.py`.
"""
from __future__ import annotations

import json
import sqlite3

from backend.deck.view import ClosedMode, SortKey, View, ViewKind

_COLUMNS = "page_key, kind, filters, sort, group_by, hidden_columns, closed_mode, show_requests, show_provisional, show_cancelled, open_levels, requests_as_cards"


def get(connection: sqlite3.Connection, page_key: str) -> View | None:
    """The view saved for the page, `None` when none is."""
    row = connection.execute(f"SELECT {_COLUMNS} FROM views WHERE page_key = ?", (page_key,)).fetchone()
    if row is None:
        return None
    return View(
        page_key=row["page_key"], kind=ViewKind(row["kind"]),
        filters={name: tuple(chosen) for name, chosen in json.loads(row["filters"]).items()},
        sort=tuple(SortKey(one["column"], one["direction"]) for one in json.loads(row["sort"])),
        group=row["group_by"], hidden_columns=tuple(json.loads(row["hidden_columns"])), closed_mode=ClosedMode(row["closed_mode"]),
        show_requests=bool(row["show_requests"]), show_provisional=bool(row["show_provisional"]), show_cancelled=bool(row["show_cancelled"]),
        open_levels={name: bool(opened) for name, opened in json.loads(row["open_levels"]).items()}, requests_as_cards=bool(row["requests_as_cards"]))


def put(connection: sqlite3.Connection, view: View, at: str) -> None:
    """Keep `view` for its page, in place of the one kept before, as of `at`."""
    connection.execute(
        f"INSERT OR REPLACE INTO views ({_COLUMNS}, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (view.page_key, view.kind.value, json.dumps({name: list(chosen) for name, chosen in view.filters.items()}, ensure_ascii=False),
         json.dumps([{"column": key.column, "direction": key.direction} for key in view.sort], ensure_ascii=False), view.group,
         json.dumps(list(view.hidden_columns), ensure_ascii=False), view.closed_mode.value, int(view.show_requests), int(view.show_provisional),
         int(view.show_cancelled), json.dumps(view.open_levels), int(view.requests_as_cards), at))
