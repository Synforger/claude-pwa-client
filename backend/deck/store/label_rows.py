"""Rows of `labels` and `item_labels`: a name is made on first use, and tied to a row or let go. Reads and writes the
tables only. Used by `service/label_service.py`.
"""
from __future__ import annotations

import sqlite3


def label_id(connection: sqlite3.Connection, name: str) -> int:
    """The id of the label `name`, made when it is not there yet."""
    connection.execute("INSERT OR IGNORE INTO labels (name) VALUES (?)", (name,))
    return connection.execute("SELECT id FROM labels WHERE name = ?", (name,)).fetchone()[0]


def attach(connection: sqlite3.Connection, item_id: int, name: str) -> bool:
    """Tie the label to the row. → False when it was tied already."""
    cursor = connection.execute(
        "INSERT OR IGNORE INTO item_labels (item_id, label_id) VALUES (?, ?)", (item_id, label_id(connection, name))
    )
    return cursor.rowcount == 1


def detach(connection: sqlite3.Connection, item_id: int, name: str) -> bool:
    """Let the label go from the row. → False when it was not tied."""
    cursor = connection.execute(
        "DELETE FROM item_labels WHERE item_id = ? AND label_id = (SELECT id FROM labels WHERE name = ?)", (item_id, name)
    )
    return cursor.rowcount == 1


def names_of(connection: sqlite3.Connection, item_id: int) -> list[str]:
    rows = connection.execute(
        "SELECT labels.name FROM item_labels JOIN labels ON labels.id = item_labels.label_id "
        "WHERE item_labels.item_id = ? ORDER BY labels.name",
        (item_id,),
    )
    return [row[0] for row in rows]


def item_ids_with(connection: sqlite3.Connection, name: str) -> list[int]:
    rows = connection.execute(
        "SELECT item_labels.item_id FROM item_labels JOIN labels ON labels.id = item_labels.label_id "
        "WHERE labels.name = ? ORDER BY item_labels.item_id",
        (name,),
    )
    return [row[0] for row in rows]


def names_by_item(connection: sqlite3.Connection) -> dict[int, list[str]]:
    """The names tied to each row that has any, by row id (names in order)."""
    found: dict[int, list[str]] = {}
    rows = connection.execute(
        "SELECT item_labels.item_id, labels.name FROM item_labels JOIN labels ON labels.id = item_labels.label_id "
        "ORDER BY item_labels.item_id, labels.name"
    )
    for item_id, name in rows:
        found.setdefault(item_id, []).append(name)
    return found
