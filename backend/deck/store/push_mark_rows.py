"""Rows of `push_marks`: the keys of what the push has told, and keeping more of them. Reads and writes the table only.
Used by `service/push_mark_service.py`.
"""
from __future__ import annotations

import sqlite3
from typing import Iterable


def list_keys(connection: sqlite3.Connection) -> set[str]:
    """Every key that is marked."""
    return {row["key"] for row in connection.execute("SELECT key FROM push_marks")}


def add_all(connection: sqlite3.Connection, keys: Iterable[str], at: str) -> None:
    """Mark each key at `at` (a key already marked keeps its first time)."""
    connection.executemany("INSERT OR IGNORE INTO push_marks (key, sent_at) VALUES (?, ?)", [(key, at) for key in keys])
