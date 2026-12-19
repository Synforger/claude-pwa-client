"""Writes the sums `rules/estimate_rollup.py` finds: after an estimate is put or changed under a row, or a row moves under another, each
row above it takes the sum of what is under it, and each change is a line of the record of that row (the value that went is kept
there), marked as written by itself. Runs inside the transaction of the write that caused it. Used by `service/item_insert.py` and
`service/item_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.item import ESTIMATE_FIELDS
from backend.deck.rules import change_events
from backend.deck.rules.estimate_rollup import rolled_up
from backend.deck.store import event_log, item_rows
from backend.deck.writer import Writer

# What the line of the record says of a value that was written as the sum of what is under the row, in the `auto` key of its details.
AUTO_SUMMED = "children_sum"


def roll_up_from(connection: sqlite3.Connection, now: str, writer: Writer, parent_id: int | None) -> None:
    """Bring the estimate of the row `parent_id` and of every row above it to the sum of what is under each."""
    if parent_id is None:
        return
    items = {item.id: item for item in item_rows.list_all(connection) if item.id is not None}
    for after in rolled_up(items, parent_id):
        before = items[after.id]
        item_rows.replace(connection, after.with_changes(updated_at=now))
        for kind, details in change_events.field_events(before, after, frozenset(ESTIMATE_FIELDS)):
            event_log.append(connection, after.id or 0, now, writer, kind, {**details, "auto": AUTO_SUMMED})
