"""Whether what a due day says it is fitted to is there: the row of `deadline:<row>` and `after:<row>` in this book, the event of `event:<id>` in the calendar of this book. The
shape of the text is `rules/due_follows.py`'s; this asks the book, so it reads the tables. Used by `service/item_insert.py` and `service/item_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.item import Item
from backend.deck.rules.due_follows import EVENT_KIND, OPERATOR_FOLLOW, Follow, parse_follow
from backend.deck.store import calendar_rows, item_rows


def follow_target_problems(connection: sqlite3.Connection, before: Item | None, after: Item) -> list[str]:
    """`invalid_due_follows:row_not_found` or `invalid_due_follows:event_not_found` for a `due_follows` that is written now (it differs from the row's before) and names a row or an event
    this book does not hold; empty for the other forms and for one that is as it was (a row whose target has gone since is not stopped by it)."""
    if before is not None and before.due_follows == after.due_follows:
        return []
    found = parse_follow(after.due_follows)
    if not isinstance(found, Follow) or found.kind == OPERATOR_FOLLOW:
        return []
    if found.kind == EVENT_KIND:
        return [] if calendar_rows.entry_times_of(connection, found.target) is not None else ["invalid_due_follows:event_not_found"]
    return [] if item_rows.get(connection, int(found.target)) is not None else ["invalid_due_follows:row_not_found"]
