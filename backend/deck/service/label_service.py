"""The list of labels a book keeps (a name and what it gathers), and tying a label of the list to a row or letting it go, with a line of the record each time a
row is changed. A name that is not on the list is refused when it is tied (`label_not_listed:<name>`); a name a row holds already stays on the row when it is
not on the list. Called by the HTTP and command mouths.
"""
from __future__ import annotations

import sqlite3

from backend.deck.refused import Refused
from backend.deck.rules.approval_line import REVIEW_KEY
from backend.deck.rules.required_fields import is_blank
from backend.deck.store import event_log, item_rows, label_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.label_rows import ListedLabel
from backend.deck.vocabulary import EventKind
from backend.deck.writer import Writer

NOT_LISTED = "label_not_listed"


def list_labels(database: DeckDatabase) -> list[ListedLabel]:
    """Every label of the list, in the order the names sort."""
    with database.reading() as connection:
        return label_rows.listed(connection)


def add_to_list(database: DeckDatabase, writer: Writer, name: str, note: str, *, on: int | None = None, at: str | None = None) -> bool:
    """Put `name` on the list with what it gathers (`note`). → False when the name is on the list already (nothing is changed then). A tab's addition is told to the
    operator as a change, on the row `on` names (a line of the record is a row's; the doors always name one, and an addition that names none is on the list and in no line)."""
    if is_blank(name):
        raise Refused(["empty_label"])
    if is_blank(note):
        raise Refused(["empty_label_note"])
    now = database.stamp(at)
    name = name.strip()
    with database.transaction() as connection:
        if on is not None and item_rows.get(connection, on) is None:
            raise Refused(["not_found"])
        added = label_rows.list_label(connection, ListedLabel(name, note.strip(), writer.id, now))
        if added and on is not None:
            told = {} if writer.is_human else {REVIEW_KEY: True}
            event_log.append(connection, on, now, writer, EventKind.LABEL_ADDED, {"name": name, "note": note.strip(), "listed": True, **told})
        return added


def add_label(database: DeckDatabase, writer: Writer, item_id: int, name: str, *, at: str | None = None) -> bool:
    """Tie `name` of the list to the row. → False when it was tied already (nothing is recorded then)."""
    return _change(database, writer, item_id, name, EventKind.LABEL_ADDED, at)


def remove_label(database: DeckDatabase, writer: Writer, item_id: int, name: str, *, at: str | None = None) -> bool:
    """Let `name` go from the row. → False when it was not tied."""
    return _change(database, writer, item_id, name, EventKind.LABEL_REMOVED, at)


def attach_listed(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, name: str) -> bool:
    """Tie `name` of the list to the row inside the transaction of the caller, with the line of the record. → False when it was tied already (nothing is
    recorded then). Raises `Refused` for a blank name (`empty_label`) and for a name that is not on the list (`label_not_listed:<name>`). The one judgement of
    tying, used by the door that ties one label and by the one that makes a row with its labels."""
    name = _stripped(name)
    if not label_rows.is_listed(connection, name):
        raise Refused([f"{NOT_LISTED}:{name}"])
    changed = label_rows.attach(connection, item_id, name)
    if changed:
        event_log.append(connection, item_id, now, writer, EventKind.LABEL_ADDED, {"name": name})
    return changed


def _stripped(name: str) -> str:
    if is_blank(name):
        raise Refused(["empty_label"])
    return name.strip()


def _change(database: DeckDatabase, writer: Writer, item_id: int, name: str, kind: EventKind, at: str | None) -> bool:
    name = _stripped(name)
    now = database.stamp(at)
    with database.transaction() as connection:
        if item_rows.get(connection, item_id) is None:
            raise Refused(["not_found"])
        if kind is EventKind.LABEL_ADDED:
            return attach_listed(connection, now, writer, item_id, name)
        changed = label_rows.detach(connection, item_id, name)
        if changed:
            event_log.append(connection, item_id, now, writer, kind, {"name": name})
        return changed
