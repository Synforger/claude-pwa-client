"""Rows of `proposals` and `proposal_entries`. Reads and writes the tables only. Used by `service/proposal_service.py` and
`service/proposal_attach.py`.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any, Mapping

from backend.deck.proposal import EntryKind, Proposal, ProposalEntry


def _proposal(row: sqlite3.Row) -> Proposal:
    return Proposal(row["id"], row["name"], row["tab"], row["reason"], row["created_at"], row["summary"], row["context"], row["tier"],
                    row["since_last"], row["now_state"], row["if_passed"])


def _entry(row: sqlite3.Row) -> ProposalEntry:
    return ProposalEntry(row["id"], row["proposal_id"], EntryKind(row["kind"]), row["item_id"], row["created_at"],
                         json.loads(row["changes"]), row["settled_at"])


def get_proposal(connection: sqlite3.Connection, proposal_id: int) -> Proposal | None:
    row = connection.execute("SELECT * FROM proposals WHERE id = ?", (proposal_id,)).fetchone()
    return None if row is None else _proposal(row)


def find_proposal(connection: sqlite3.Connection, tab: str, tier: str, name: str) -> Proposal | None:
    """The bundle of the tier `tier` named `name`, whichever of its tabs made it. A bundle made before the tier was kept (its tier is empty)
    is the one of the tab `tab` and that name, when the tier has none."""
    if tier:
        row = connection.execute("SELECT * FROM proposals WHERE tier = ? AND name = ? ORDER BY id LIMIT 1", (tier, name)).fetchone()
        if row is not None:
            return _proposal(row)
    row = connection.execute("SELECT * FROM proposals WHERE tab = ? AND name = ? AND tier = ''", (tab, name)).fetchone()
    return None if row is None else _proposal(row)


def list_proposals(connection: sqlite3.Connection) -> list[Proposal]:
    """Every proposal, oldest first."""
    return [_proposal(row) for row in connection.execute("SELECT * FROM proposals ORDER BY id")]


def add_proposal(connection: sqlite3.Connection, tab: str, name: str, now: str, *, reason: str = "", summary: str = "", context: str = "",
                 tier: str = "", since_last: str = "", now_state: str = "", if_passed: str = "") -> Proposal:
    cursor = connection.execute(
        "INSERT INTO proposals (name, tab, reason, created_at, summary, context, tier, since_last, now_state, if_passed) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (name, tab, reason, now, summary, context, tier, since_last, now_state, if_passed))
    return Proposal(cursor.lastrowid or 0, name, tab, reason, now, summary, context, tier, since_last, now_state, if_passed)


def set_words(connection: sqlite3.Connection, proposal_id: int, *, reason: str, summary: str, context: str, since_last: str, now_state: str,
              if_passed: str) -> None:
    """Put the texts of a bundle in place of the ones it held."""
    connection.execute("UPDATE proposals SET reason = ?, summary = ?, context = ?, since_last = ?, now_state = ?, if_passed = ? WHERE id = ?",
                       (reason, summary, context, since_last, now_state, if_passed, proposal_id))


def set_tab(connection: sqlite3.Connection, proposal_id: int, tab: str, name: str) -> None:
    """Hand the proposal to `tab`, under `name` (the table holds one bundle of a name for a tab)."""
    connection.execute("UPDATE proposals SET tab = ?, name = ? WHERE id = ?", (tab, name, proposal_id))


def set_proposer(connection: sqlite3.Connection, proposal_id: int, tab: str, tier: str) -> None:
    """The tab that put the bundle forward last, and its tier (the one the bundle had when it was made before the tier was kept). A bundle of the
    same name that was made before the tier was kept, for that tab, is put aside under another name: the table holds one bundle of a name for a tab."""
    name = connection.execute("SELECT name FROM proposals WHERE id = ?", (proposal_id,)).fetchone()["name"]
    connection.execute("UPDATE proposals SET name = name || ' (before)' WHERE tab = ? AND name = ? AND tier = '' AND id != ?", (tab, name, proposal_id))
    connection.execute("UPDATE proposals SET tab = ?, tier = ? WHERE id = ?", (tab, tier, proposal_id))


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


def live_back_to(connection: sqlite3.Connection, item_id: int) -> str | None:
    """The state a row was put back from (`back_to` of its `add` entry that the operator has not decided yet), None when the row carries no such mark."""
    for row in connection.execute("SELECT changes FROM proposal_entries WHERE item_id = ? AND kind = ? AND settled_at IS NULL ORDER BY id DESC",
                                  (item_id, EntryKind.ADD.value)):
        kept = json.loads(row["changes"]).get("back_to")
        if kept:
            return kept
    return None


def live_back_marks(connection: sqlite3.Connection) -> dict[int, str]:
    """`live_back_to` for every row that carries the mark: {row number: the state it was put back from}."""
    marks: dict[int, str] = {}
    for row in connection.execute("SELECT item_id, changes FROM proposal_entries WHERE kind = ? AND settled_at IS NULL ORDER BY id", (EntryKind.ADD.value,)):
        kept = json.loads(row["changes"]).get("back_to")
        if kept:
            marks[row["item_id"]] = kept
    return marks


def settle_adds_of(connection: sqlite3.Connection, item_id: int, now: str, *, except_entry: int = 0) -> None:
    """Settle every `add` entry of the row `item_id` that is not settled (the bundles that once put it forward and were confirmed): a row put back
    to provisional is in the new bundle only, and the old entries do not wake up with it."""
    connection.execute("UPDATE proposal_entries SET settled_at = ? WHERE item_id = ? AND kind = ? AND settled_at IS NULL AND id != ?",
                       (now, item_id, EntryKind.ADD.value, except_entry))
