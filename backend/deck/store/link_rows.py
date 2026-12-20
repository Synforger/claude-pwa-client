"""Rows of `links` as `Link` values. Reads and writes the table only. Used by `service/link_service.py` and
`service/read_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.link import Link
from backend.deck.vocabulary import LinkKind

_COLUMNS = "id, kind, item_id, other_id, external_db, created_at"


def _to_link(row: sqlite3.Row) -> Link:
    return Link(LinkKind(row["kind"]), row["item_id"], row["other_id"], row["external_db"], row["id"], row["created_at"])


def list_all(connection: sqlite3.Connection) -> list[Link]:
    return [_to_link(row) for row in connection.execute(f"SELECT {_COLUMNS} FROM links ORDER BY id")]


def get(connection: sqlite3.Connection, link_id: int) -> Link | None:
    row = connection.execute(f"SELECT {_COLUMNS} FROM links WHERE id = ?", (link_id,)).fetchone()
    return _to_link(row) if row is not None else None


def list_of_item(connection: sqlite3.Connection, item_id: int) -> list[Link]:
    """The lines that start at, or end at, the row."""
    rows = connection.execute(f"SELECT {_COLUMNS} FROM links WHERE item_id = ? OR other_id = ? ORDER BY id", (item_id, item_id))
    return [_to_link(row) for row in rows]


def find(connection: sqlite3.Connection, kind: LinkKind, item_id: int, other_id: int | None, external_db: str | None) -> Link | None:
    row = connection.execute(
        f"SELECT {_COLUMNS} FROM links WHERE kind = ? AND item_id = ? AND other_id IS ? AND external_db IS ?",
        (kind.value, item_id, other_id, external_db),
    ).fetchone()
    return _to_link(row) if row is not None else None


def add(connection: sqlite3.Connection, link: Link) -> int:
    cursor = connection.execute(
        "INSERT INTO links (kind, item_id, other_id, external_db, created_at) VALUES (?, ?, ?, ?, ?)",
        (link.kind.value, link.item_id, link.other_id, link.external_db, link.created_at),
    )
    return int(cursor.lastrowid)


def remove(connection: sqlite3.Connection, link_id: int) -> None:
    connection.execute("DELETE FROM links WHERE id = ?", (link_id,))
