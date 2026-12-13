"""The record of what happened to the rows: lines are only added (the table refuses a change or a removal), each with the
time, who wrote it, what kind of thing happened and the details as JSON. Used by `service/`.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from backend.deck.event import Event
from backend.deck.vocabulary import EventKind, State, WriterKind
from backend.deck.writer import Writer


def append(connection: sqlite3.Connection, item_id: int, at: str, writer: Writer, kind: EventKind, payload: dict[str, Any]) -> None:
    """Add one line to the record of the row `item_id`."""
    connection.execute(
        "INSERT INTO events (item_id, at, writer_kind, writer_id, kind, payload) VALUES (?, ?, ?, ?, ?, ?)",
        (item_id, at, writer.kind.value, writer.id, kind.value, json.dumps(payload, ensure_ascii=False, sort_keys=True)),
    )


def read(connection: sqlite3.Connection, item_id: int | None = None) -> list[Event]:
    """The lines of the row `item_id` (of every row for `None`), oldest first."""
    query = "SELECT id, item_id, at, writer_kind, writer_id, kind, payload FROM events"
    rows = connection.execute(f"{query} WHERE item_id = ? ORDER BY id", (item_id,)) if item_id is not None \
        else connection.execute(f"{query} ORDER BY id")
    return [
        Event(row["id"], row["item_id"], row["at"], WriterKind(row["writer_kind"]), row["writer_id"],
              EventKind(row["kind"]), json.loads(row["payload"]))
        for row in rows
    ]


def last_times(connection: sqlite3.Connection) -> dict[int, str]:
    """The time of the last line of the record of each row, by row id."""
    return {row[0]: row[1] for row in connection.execute("SELECT item_id, MAX(at) FROM events GROUP BY item_id")}


def done_times(connection: sqlite3.Connection) -> dict[int, str]:
    """The time of the last line that moved each row into `done`, by row id (a row never done has none)."""
    return {row[0]: row[1] for row in connection.execute(
        "SELECT item_id, MAX(at) FROM events WHERE kind = ? AND json_extract(payload, '$.to') = ? GROUP BY item_id",
        (EventKind.STATE_CHANGED.value, State.DONE.value))}
