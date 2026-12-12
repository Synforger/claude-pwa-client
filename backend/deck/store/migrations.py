"""The way the tables of a Deck file are made and brought up to date: numbered steps, each taken once, in one transaction, and
noted in the table `schema_version`. A file made by a newer client (a version past the last step known here) is refused
rather than read wrongly; steps that skip a number or repeat one are refused too. The steps themselves are in
`store/migration_steps/`, listed in `store/migration_list.py`. Used by `store/deck_database.py`.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Sequence

_VERSION_TABLE = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL
)
"""


@dataclass(frozen=True, slots=True)
class Migration:
    """A step: the number it is taken at (1, 2, ...), a name for the record, and the SQL script it runs."""

    version: int
    name: str
    script: str


class UnsupportedVersion(Exception):
    """The file was made by a newer Deck than this one knows."""


def current_version(connection: sqlite3.Connection) -> int:
    """The number of the last step the file took (0 for a new file)."""
    connection.execute(_VERSION_TABLE)
    return connection.execute("SELECT COALESCE(MAX(version), 0) FROM schema_version").fetchone()[0]


def apply_migrations(connection: sqlite3.Connection, migrations: Sequence[Migration], now: str) -> int:
    """Take the steps the file has not taken, stamping each with `now`. → the version the file is at. Raises
    `UnsupportedVersion` for a file past the last step, `ValueError` for steps that are not numbered 1, 2, 3, ... A step
    that fails leaves the file at the version before it."""
    if [step.version for step in migrations] != list(range(1, len(migrations) + 1)):
        raise ValueError("the steps must be numbered 1, 2, 3, ... with none missing")
    current = current_version(connection)
    if current > len(migrations):
        raise UnsupportedVersion(f"the file is at version {current}, this Deck knows up to {len(migrations)}")
    for step in migrations[current:]:
        _take_step(connection, step, now)
    return len(migrations)


def _take_step(connection: sqlite3.Connection, step: Migration, now: str) -> None:
    note = "INSERT INTO schema_version (version, name, applied_at) VALUES ({}, '{}', '{}');".format(
        int(step.version), step.name.replace("'", "''"), now.replace("'", "''")
    )
    try:
        connection.executescript(f"BEGIN;\n{step.script}\n{note}\nCOMMIT;")
    except BaseException:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
