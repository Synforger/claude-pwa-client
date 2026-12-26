"""The record of what happened to the rows: lines are only added (the table refuses a change or a removal), each with the
time, who wrote it, what kind of thing happened and the details as JSON. Used by `service/`.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any, Callable

from backend.deck.event import Event
from backend.deck.rules.party_form import PartyForm
from backend.deck.store.deck_database import parties_of
from backend.deck.vocabulary import EventKind, State, WriterKind
from backend.deck.writer import Writer


# The words of a line that hold a tier id: the tier of the writer, and the two sides of a change of the owner, the assignee or the reviewer.
_TIER_WORD = "by_tier"
_TIER_CHANGES = ("owner", "assignee", "reviewer")

_SELECT = "SELECT id, item_id, at, writer_kind, writer_id, kind, payload FROM events"


def append(connection: sqlite3.Connection, item_id: int, at: str, writer: Writer, kind: EventKind, payload: dict[str, Any]) -> None:
    """Add one line to the record of the row `item_id`."""
    connection.execute(
        "INSERT INTO events (item_id, at, writer_kind, writer_id, kind, payload) VALUES (?, ?, ?, ?, ?, ?)",
        (item_id, at, writer.kind.value, writer.id, kind.value, json.dumps(_turned(payload, parties_of(connection).written), ensure_ascii=False, sort_keys=True)),
    )


def read(connection: sqlite3.Connection, item_id: int | None = None) -> list[Event]:
    """The lines of the row `item_id` (of every row for `None`), oldest first."""
    rows = connection.execute(f"{_SELECT} WHERE item_id = ? ORDER BY id", (item_id,)) if item_id is not None \
        else connection.execute(f"{_SELECT} ORDER BY id")
    return [_event(row, parties_of(connection)) for row in rows]


def _event(row: sqlite3.Row, parties: PartyForm) -> Event:
    return Event(row["id"], row["item_id"], row["at"], WriterKind(row["writer_kind"]), row["writer_id"],
                 EventKind(row["kind"]), _turned(json.loads(row["payload"]), parties.read))


def _turned(payload: dict[str, Any], turn: Callable[[str | None], str | None]) -> dict[str, Any]:
    """`payload` with its tier ids turned (`PartyForm.written` for the file, `PartyForm.read` for a reader); a line that holds none is as it was."""
    turned = dict(payload)
    if isinstance(turned.get(_TIER_WORD), str):
        turned[_TIER_WORD] = turn(turned[_TIER_WORD])
    for name in _TIER_CHANGES:
        change = turned.get(name)
        if isinstance(change, dict):
            turned[name] = {side: turn(value) if isinstance(value, str) else value for side, value in change.items()}
    return turned


def last_times(connection: sqlite3.Connection) -> dict[int, str]:
    """The time of the last line of the record of each row, by row id. A line Deck's own look wrote (`patrolled`: that a day was told, what a due day was fitted to) is no touch of the row."""
    return {row[0]: row[1] for row in connection.execute("SELECT item_id, MAX(at) FROM events WHERE kind != ? GROUP BY item_id", (EventKind.PATROLLED.value,))}


def state_times(connection: sqlite3.Connection) -> dict[int, str]:
    """The time of the last line that wrote the state of each row, by row id: the line that made it, or the last that moved it (`state_changed`)."""
    return {row[0]: row[1] for row in connection.execute(
        "SELECT item_id, MAX(at) FROM events WHERE kind IN (?, ?) GROUP BY item_id", (EventKind.CREATED.value, EventKind.STATE_CHANGED.value))}


def done_times(connection: sqlite3.Connection) -> dict[int, str]:
    """The time of the last line that moved each row into `done`, by row id (a row never done has none)."""
    return {row[0]: row[1] for row in connection.execute(
        "SELECT item_id, MAX(at) FROM events WHERE kind = ? AND json_extract(payload, '$.to') = ? GROUP BY item_id",
        (EventKind.STATE_CHANGED.value, State.DONE.value))}


def read_due_changes(connection: sqlite3.Connection) -> list[Event]:
    """The lines that changed the due day of a row (`dates_changed` lines that name `due`), oldest first."""
    rows = connection.execute(f"{_SELECT} WHERE kind = ? AND json_extract(payload, '$.due') IS NOT NULL ORDER BY id",
                              (EventKind.DATES_CHANGED.value,))
    return [_event(row, parties_of(connection)) for row in rows]


def read_review_lines(connection: sqlite3.Connection) -> list[Event]:
    """The lines that tell the operator of a change a tab made on its own (payload `review`) and the lines that say the operator saw
    one (`reviewed`), oldest first."""
    rows = connection.execute(f"{_SELECT} WHERE kind = ? OR json_extract(payload, '$.review') = 1 ORDER BY id", (EventKind.REVIEWED.value,))
    return [_event(row, parties_of(connection)) for row in rows]
