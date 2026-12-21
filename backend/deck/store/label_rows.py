"""Rows of `labels` (the list a book keeps: a name, what it gathers, who put it on the list and when) and `item_labels` (a name tied to a row, kept
when the name is not on the list). Reads and writes the tables only. Used by `service/label_service.py`.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ListedLabel:
    """A label of the list: its name, what it gathers (`note`), and who put it on the list and when."""

    name: str
    note: str | None
    added_by: str | None
    added_at: str | None


def listed(connection: sqlite3.Connection) -> list[ListedLabel]:
    """Every label of the list, in the order the names sort."""
    rows = connection.execute("SELECT name, note, added_by, added_at FROM labels ORDER BY name")
    return [ListedLabel(*row) for row in rows]


def is_listed(connection: sqlite3.Connection, name: str) -> bool:
    return connection.execute("SELECT 1 FROM labels WHERE name = ?", (name,)).fetchone() is not None


def list_label(connection: sqlite3.Connection, label: ListedLabel) -> bool:
    """Put the label on the list. → False when its name is on the list already (nothing is changed then)."""
    cursor = connection.execute(
        "INSERT OR IGNORE INTO labels (name, note, added_by, added_at) VALUES (?, ?, ?, ?)",
        (label.name, label.note, label.added_by, label.added_at),
    )
    return cursor.rowcount == 1


def attach(connection: sqlite3.Connection, item_id: int, name: str) -> bool:
    """Tie the label to the row. → False when it was tied already."""
    cursor = connection.execute("INSERT OR IGNORE INTO item_labels (item_id, name) VALUES (?, ?)", (item_id, name))
    return cursor.rowcount == 1


def detach(connection: sqlite3.Connection, item_id: int, name: str) -> bool:
    """Let the label go from the row. → False when it was not tied."""
    cursor = connection.execute("DELETE FROM item_labels WHERE item_id = ? AND name = ?", (item_id, name))
    return cursor.rowcount == 1


def names_of(connection: sqlite3.Connection, item_id: int) -> list[str]:
    rows = connection.execute("SELECT name FROM item_labels WHERE item_id = ? ORDER BY name", (item_id,))
    return [row[0] for row in rows]


def item_ids_with(connection: sqlite3.Connection, name: str) -> list[int]:
    rows = connection.execute("SELECT item_id FROM item_labels WHERE name = ? ORDER BY item_id", (name,))
    return [row[0] for row in rows]


def names_by_item(connection: sqlite3.Connection) -> dict[int, list[str]]:
    """The names tied to each row that has any, by row id (names in order)."""
    found: dict[int, list[str]] = {}
    for item_id, name in connection.execute("SELECT item_id, name FROM item_labels ORDER BY item_id, name"):
        found.setdefault(item_id, []).append(name)
    return found
