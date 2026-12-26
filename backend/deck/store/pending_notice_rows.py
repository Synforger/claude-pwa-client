"""Rows of `pending_notices` as `PendingNotice` values: keep one, list those not yet delivered, mark one delivered, count an
attempt, give one up, read one by its id. Reads and writes the table only. Used by `service/pending_notice_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.notice import Notice
from backend.deck.pending_notice import PendingNotice
from backend.deck.vocabulary import NoticeKind


def add(connection: sqlite3.Connection, notice: Notice, created_at: str) -> int:
    """Keep a notice. → its line's id."""
    cursor = connection.execute(
        "INSERT INTO pending_notices (kind, to_party, item_id, detail, created_at) VALUES (?, ?, ?, ?, ?)",
        (notice.kind.value, notice.to, notice.item_id, notice.detail, created_at),
    )
    return int(cursor.lastrowid)


def list_open(connection: sqlite3.Connection) -> list[PendingNotice]:
    """The notices neither delivered nor given up, oldest first. A line of a kind Deck no longer sends (`forked`, owed when Deck stopped making
    forks) is left out: it was a message to a fork that is not made any more."""
    kinds = [kind.value for kind in NoticeKind]
    rows = connection.execute(
        "SELECT id, kind, to_party, item_id, detail, created_at, attempts FROM pending_notices "
        f"WHERE delivered_at IS NULL AND gave_up_at IS NULL AND kind IN ({', '.join('?' * len(kinds))}) ORDER BY id", kinds
    )
    return [
        PendingNotice(row["id"], Notice(NoticeKind(row["kind"]), row["to_party"], row["item_id"], row["detail"]),
                      row["created_at"], row["attempts"])
        for row in rows
    ]


def get(connection: sqlite3.Connection, notice_id: int) -> PendingNotice | None:
    """The line `notice_id` whatever became of it, or None for an id that was never kept (a kind Deck no longer sends is read as None too)."""
    row = connection.execute(
        "SELECT id, kind, to_party, item_id, detail, created_at, attempts FROM pending_notices WHERE id = ?", (notice_id,)).fetchone()
    if row is None or row["kind"] not in {kind.value for kind in NoticeKind}:
        return None
    return PendingNotice(row["id"], Notice(NoticeKind(row["kind"]), row["to_party"], row["item_id"], row["detail"]), row["created_at"], row["attempts"])


def sent_details(connection: sqlite3.Connection, kind: NoticeKind) -> list[tuple[str, str]]:
    """The (tab, detail) of every notice of `kind` that was ever kept, delivered or not: what was said is not said twice."""
    return [(row["to_party"], row["detail"]) for row in connection.execute("SELECT to_party, detail FROM pending_notices WHERE kind = ? ORDER BY id", (kind.value,))]


def lines_of(connection: sqlite3.Connection, kind: NoticeKind) -> list[PendingNotice]:
    """Every line of `kind` ever kept, whatever became of it, oldest first."""
    rows = connection.execute("SELECT id, to_party, item_id, detail, created_at, attempts FROM pending_notices WHERE kind = ? ORDER BY id", (kind.value,))
    return [PendingNotice(row["id"], Notice(kind, row["to_party"], row["item_id"], row["detail"]), row["created_at"], row["attempts"]) for row in rows]


def given_up_since(connection: sqlite3.Connection, kind: NoticeKind, since: str) -> list[PendingNotice]:
    """The lines of `kind` given up at `since` or later, oldest first."""
    rows = connection.execute(
        "SELECT id, to_party, item_id, detail, created_at, attempts FROM pending_notices WHERE kind = ? AND gave_up_at >= ? ORDER BY id", (kind.value, since))
    return [PendingNotice(row["id"], Notice(kind, row["to_party"], row["item_id"], row["detail"]), row["created_at"], row["attempts"]) for row in rows]


def mark_delivered(connection: sqlite3.Connection, notice_id: int, at: str) -> None:
    connection.execute("UPDATE pending_notices SET delivered_at = ?, last_attempt_at = ? WHERE id = ?", (at, at, notice_id))


def count_attempt(connection: sqlite3.Connection, notice_id: int, at: str) -> None:
    connection.execute(
        "UPDATE pending_notices SET attempts = attempts + 1, last_attempt_at = ? WHERE id = ?", (at, notice_id)
    )


def give_up(connection: sqlite3.Connection, notice_id: int, at: str) -> None:
    connection.execute("UPDATE pending_notices SET gave_up_at = ? WHERE id = ?", (at, notice_id))
