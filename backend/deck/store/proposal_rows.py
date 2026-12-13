"""Rows of `proposals` and `proposal_entries`. Reads and writes the tables only. Used by `service/proposal_service.py` and
`service/proposal_attach.py`.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any, Mapping

from backend.deck.proposal import EntryKind, Proposal, ProposalEntry


def _proposal(row: sqlite3.Row) -> Proposal:
    return Proposal(row["id"], row["name"], row["tab"], row["reason"], row["created_at"])


def _entry(row: sqlite3.Row) -> ProposalEntry:
    return ProposalEntry(row["id"], row["proposal_id"], EntryKind(row["kind"]), row["item_id"], row["created_at"],
                         json.loads(row["changes"]), row["settled_at"])


def get_proposal(connection: sqlite3.Connection, proposal_id: int) -> Proposal | None:
    row = connection.execute("SELECT * FROM proposals WHERE id = ?", (proposal_id,)).fetchone()
    return None if row is None else _proposal(row)


def find_proposal(connection: sqlite3.Connection, tab: str, name: str) -> Proposal | None:
    row = connection.execute("SELECT * FROM proposals WHERE tab = ? AND name = ?", (tab, name)).fetchone()
    return None if row is None else _proposal(row)


def list_proposals(connection: sqlite3.Connection) -> list[Proposal]:
    """Every proposal, oldest first."""
    return [_proposal(row) for row in connection.execute("SELECT * FROM proposals ORDER BY id")]


def add_proposal(connection: sqlite3.Connection, tab: str, name: str, reason: str, now: str) -> Proposal:
    cursor = connection.execute("INSERT INTO proposals (name, tab, reason, created_at) VALUES (?, ?, ?, ?)", (name, tab, reason, now))
    return Proposal(cursor.lastrowid or 0, name, tab, reason, now)


def set_reason(connection: sqlite3.Connection, proposal_id: int, reason: str) -> None:
    connection.execute("UPDATE proposals SET reason = ? WHERE id = ?", (reason, proposal_id))


def entries_of(connection: sqlite3.Connection, proposal_id: int) -> list[ProposalEntry]:
    return [_entry(row) for row in connection.execute("SELECT * FROM proposal_entries WHERE proposal_id = ? ORDER BY id", (proposal_id,))]


def all_entries(connection: sqlite3.Connection) -> list[ProposalEntry]:
    return [_entry(row) for row in connection.execute("SELECT * FROM proposal_entries ORDER BY id")]


def get_entry(connection: sqlite3.Connection, entry_id: int) -> ProposalEntry | None:
    row = connection.execute("SELECT * FROM proposal_entries WHERE id = ?", (entry_id,)).fetchone()
    return None if row is None else _entry(row)


def find_entry(connection: sqlite3.Connection, proposal_id: int, kind: EntryKind, item_id: int) -> ProposalEntry | None:
    row = connection.execute("SELECT * FROM proposal_entries WHERE proposal_id = ? AND kind = ? AND item_id = ?",
                             (proposal_id, kind.value, item_id)).fetchone()
    return None if row is None else _entry(row)


def add_entry(connection: sqlite3.Connection, proposal_id: int, kind: EntryKind, item_id: int, changes: Mapping[str, Any], now: str) -> int:
    """Put the entry in. → its id."""
    cursor = connection.execute(
        "INSERT INTO proposal_entries (proposal_id, kind, item_id, changes, created_at) VALUES (?, ?, ?, ?, ?)",
        (proposal_id, kind.value, item_id, json.dumps(dict(changes), ensure_ascii=False, sort_keys=True), now))
    return cursor.lastrowid or 0


def replace_changes(connection: sqlite3.Connection, entry_id: int, changes: Mapping[str, Any]) -> None:
    """Put the changes of an entry in place of the ones it held, and let it be decided again if it had been."""
    connection.execute("UPDATE proposal_entries SET changes = ?, settled_at = NULL WHERE id = ?",
                       (json.dumps(dict(changes), ensure_ascii=False, sort_keys=True), entry_id))


def settle(connection: sqlite3.Connection, entry_id: int, now: str) -> None:
    connection.execute("UPDATE proposal_entries SET settled_at = ? WHERE id = ?", (now, entry_id))
