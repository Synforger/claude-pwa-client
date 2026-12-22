"""Writes a plan into the book moved into, in the one transaction `DeckDatabase.transaction()` gives: the ids of the agents of the rows already there, then each table of the plan in the
order the tables point at each other. A line that fails to be written rolls the whole move back, so a move that stops halfway leaves nothing. A column the table of the book moved into has
that the rows lack is left to its default; a column the rows have that the table lacks is a refusal made before anything is written (`merge_schema_differs`). Reads and writes the tables only.
Used by `merge_run.py`.
"""
from __future__ import annotations

import sqlite3
from typing import Any, Mapping, Sequence

from backend.deck.merge.destination_rewrite import rewrite_parties
from backend.deck.merge.merge_plan import MergePlan
from backend.deck.merge.merge_request import MergeRefused, MergeRequest
from backend.deck.store.deck_database import DeckDatabase

#: The tables in the order they are written (a row is written after the rows it points at), and how a row that the table already holds is met: `IGNORE` keeps what is there
WRITE_ORDER = (("labels", "IGNORE"), ("items", ""), ("links", ""), ("item_labels", "IGNORE"), ("events", ""), ("pending_notices", ""), ("proposals", ""),
               ("proposal_entries", ""), ("questions", ""), ("views", "IGNORE"), ("push_marks", "IGNORE"), ("calendar_entries", "IGNORE"))


def check_columns(database: DeckDatabase, plan: MergePlan) -> None:
    """Raises `MergeRefused` (`merge_schema_differs`) when the rows have a column that the table of the book moved into does not."""
    with database.reading() as connection:
        differs = [f"{table}.{name}" for table, rows in plan.tables.items() for name in sorted({name for row in rows for name in row})
                   if name not in _columns(connection, table)]
    if differs:
        raise MergeRefused("merge_schema_differs", ", ".join(differs))


def write_plan(database: DeckDatabase, request: MergeRequest, plan: MergePlan) -> dict[str, int]:
    """Write the plan in one transaction. → how many rows of each table were written (a row the table kept as it was is not counted)."""
    written: dict[str, int] = {}
    with database.transaction() as connection:
        connection.execute("PRAGMA defer_foreign_keys = ON")
        # a book may hold rows that point at a row gone before the move (a record of a row removed long ago): those are the book's own and stay; only a row the move left pointing at nothing refuses it
        before = _dangling(connection)
        rewrite_parties(connection, request.agent_ids, plan.key_moves)
        for table, how in WRITE_ORDER:
            written[table] = _insert(connection, table, plan.tables.get(table, ()), how)
        problems = _dangling(connection) - before
        if problems:
            raise MergeRefused("merge_not_whole", f"{len(problems)} rows point at a row that is not there")
    return written


def _dangling(connection: sqlite3.Connection) -> set[tuple[Any, ...]]:
    """The rows that point at a row that is not there, each as `(table, rowid, table pointed at, which key)`."""
    return {tuple(row) for row in connection.execute("PRAGMA foreign_key_check").fetchall()}


def _insert(connection: sqlite3.Connection, table: str, rows: Sequence[Mapping[str, Any]], how: str) -> int:
    count = 0
    for row in rows:
        names = list(row)
        marks = ", ".join("?" for _ in names)
        verb = f"INSERT OR {how}" if how else "INSERT"
        count += connection.execute(f"{verb} INTO {table} ({', '.join(names)}) VALUES ({marks})", [row[name] for name in names]).rowcount
    return count


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
