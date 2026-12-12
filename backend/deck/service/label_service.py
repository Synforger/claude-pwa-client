"""Tie a label (a name, made on first use) to a row, or let it go, with a line of the record each time. Called by the HTTP
and command mouths.
"""
from __future__ import annotations

from backend.deck.refused import Refused
from backend.deck.rules.required_fields import is_blank
from backend.deck.store import event_log, item_rows, label_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind
from backend.deck.writer import Writer


def add_label(database: DeckDatabase, writer: Writer, item_id: int, name: str, *, at: str | None = None) -> bool:
    """Tie `name` to the row. → False when it was tied already (nothing is recorded then)."""
    return _change(database, writer, item_id, name, EventKind.LABEL_ADDED, at)


def remove_label(database: DeckDatabase, writer: Writer, item_id: int, name: str, *, at: str | None = None) -> bool:
    """Let `name` go from the row. → False when it was not tied."""
    return _change(database, writer, item_id, name, EventKind.LABEL_REMOVED, at)


def _change(database: DeckDatabase, writer: Writer, item_id: int, name: str, kind: EventKind, at: str | None) -> bool:
    if is_blank(name):
        raise Refused(["empty_label"])
    name = name.strip()
    now = database.stamp(at)
    with database.transaction() as connection:
        if item_rows.get(connection, item_id) is None:
            raise Refused(["not_found"])
        changed = label_rows.attach(connection, item_id, name) if kind is EventKind.LABEL_ADDED \
            else label_rows.detach(connection, item_id, name)
        if changed:
            event_log.append(connection, item_id, now, writer, kind, {"name": name})
        return changed
