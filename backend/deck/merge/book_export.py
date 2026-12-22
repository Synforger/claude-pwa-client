"""Every table of a book that a move carries, read whole as JSON rows (a row is `{column: value}`), for the door that gives them to the other machine
(`routes/deck_export.py`). Reads only. A table that a move does not carry is named in `NOT_CARRIED` with why, so that a table a later step adds is
refused by the test until someone decides which it is; the report of the move (`docs/reference/deck.md`, "帳面を移す") is made from the same two lists.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.migrations import current_version

PEER_EXPORT_PATH = "/agent-messages/deck/export"

#: The tables carried, in the order they are read; the value is the condition a row of it must meet to be carried
CARRIED_TABLES = {
    "items": "1", "links": "1", "labels": "1", "item_labels": "1", "events": "1", "pending_notices": "1", "proposals": "1", "proposal_entries": "1",
    "questions": "1", "views": "1", "push_marks": "1",
    # The entries a calendar gives are read again from the calendar by the machine that keeps the book; the ones only Deck has exist nowhere else
    "calendar_entries": "deck_only = 1",
}
#: The tables not carried, and why
NOT_CARRIED = {
    "calendar_syncs": "the state of this machine's reading of the calendars (sync tokens); the machine that keeps the book reads its own",
    "calendar_book_sync": "when this machine last tried to read the calendars; the machine that keeps the book has its own",
    "schema_version": "the steps this file has taken; the file moved into has taken its own",
}


def export_book(database: DeckDatabase) -> dict[str, Any]:
    """`{schema_version, tables: {name: [row, ...]}}` of the carried tables of the book, every row by its rowid."""
    with database.reading() as connection:
        tables = {name: _rows(connection, name, condition) for name, condition in CARRIED_TABLES.items()}
        return {"schema_version": current_version(connection), "tables": tables}


def _rows(connection: sqlite3.Connection, table: str, condition: str) -> list[dict[str, Any]]:
    return [dict(row) for row in connection.execute(f"SELECT * FROM {table} WHERE {condition} ORDER BY rowid")]
