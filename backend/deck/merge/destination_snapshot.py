"""What the book moved into holds before the move, as far as the plan needs it: the numbers the new rows take on from, the rows' words the double candidates are
found by, the keys that must stay one of a kind, and where the goals end. Reads only. Used by `merge_run.py`; judged by `merge_plan.py`.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

#: The tables whose numbers a move takes on from (the tables keep their own count, `sqlite_sequence`, which is above the last number after rows were removed)
SEQUENCED_TABLES = ("items", "events", "proposals")


@dataclass(frozen=True, slots=True)
class ExistingRow:
    """A row of the book moved into: its number, the words it is found double by, and the two keys that stay one of a kind."""

    id: int
    title: str
    request_text: str | None
    permanent_key: str | None
    source_name: str | None
    source_id: str | None


@dataclass(frozen=True, slots=True)
class DestinationSnapshot:
    """`last_numbers` is the last number each of `SEQUENCED_TABLES` has used; `next_goal_position` the position after the last goal (a row with no parent);
    `proposal_names` the `(tab, name)` of every proposal (one bundle of a name for a tab)."""

    last_numbers: dict[str, int]
    rows: tuple[ExistingRow, ...]
    next_goal_position: int
    proposal_names: frozenset[tuple[str, str]]


def read_snapshot(connection: sqlite3.Connection) -> DestinationSnapshot:
    """The snapshot of the book `connection` is of."""
    last = {table: max(_last_number(connection, table), _last_sequence(connection, table)) for table in SEQUENCED_TABLES}
    rows = tuple(ExistingRow(*row) for row in connection.execute(
        "SELECT id, title, request_text, permanent_key, source_name, source_id FROM items ORDER BY id"))
    position = connection.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM items WHERE parent_id IS NULL").fetchone()[0]
    names = frozenset((row[0], row[1]) for row in connection.execute("SELECT tab, name FROM proposals"))
    return DestinationSnapshot(last, rows, position, names)


def _last_number(connection: sqlite3.Connection, table: str) -> int:
    return connection.execute(f"SELECT COALESCE(MAX(id), 0) FROM {table}").fetchone()[0]


def _last_sequence(connection: sqlite3.Connection, table: str) -> int:
    row = connection.execute("SELECT seq FROM sqlite_sequence WHERE name = ?", (table,)).fetchone()
    return int(row[0]) if row is not None else 0
