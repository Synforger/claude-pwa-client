"""Keep the notices a write owes to tabs until they are delivered: keep them (right after the write that named them), list those
still owed, mark one delivered, count a failed try, and give up a notice that is older than `MAX_AGE` (a tab that never
comes back is not tried for ever; the line stays, marked). Called by the mouth that sends the messages (the doors
and the patrol in `loops.py`); nothing here sends.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Sequence

from backend.deck.notice import Notice
from backend.deck.pending_notice import PendingNotice
from backend.deck.rules.dates import parse_time
from backend.deck.store import pending_notice_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import NoticeKind

# How long a notice is tried: a week is the longest a tab is left alone in a normal run of work.
MAX_AGE = timedelta(days=7)


def keep_notices(database: DeckDatabase, notices: Sequence[Notice], *, at: str | None = None) -> list[PendingNotice]:
    """Keep each notice as owed. → the lines kept, with their ids (nothing for no notice)."""
    if not notices:
        return []
    now = database.stamp(at)
    with database.transaction() as connection:
        return [PendingNotice(pending_notice_rows.add(connection, notice, now), notice, now) for notice in notices]


def owed_notices(database: DeckDatabase) -> list[PendingNotice]:
    """The notices neither delivered nor given up, oldest first."""
    with database.reading() as connection:
        return pending_notice_rows.list_open(connection)


def get_notice(database: DeckDatabase, notice_id: int) -> PendingNotice | None:
    """The kept notice `notice_id` (delivered or not), None when there is none."""
    with database.reading() as connection:
        return pending_notice_rows.get(connection, notice_id)


def sent_details(database: DeckDatabase, kind: NoticeKind) -> list[tuple[str, str]]:
    """The (tab, detail) of every notice of `kind` ever kept, whatever became of it."""
    with database.reading() as connection:
        return pending_notice_rows.sent_details(connection, kind)


def mark_delivered(database: DeckDatabase, notice_id: int) -> None:
    now = database.now()
    with database.transaction() as connection:
        pending_notice_rows.mark_delivered(connection, notice_id, now)


def count_failed_try(database: DeckDatabase, notice_id: int) -> None:
    now = database.now()
    with database.transaction() as connection:
        pending_notice_rows.count_attempt(connection, notice_id, now)


def give_up_old(database: DeckDatabase) -> list[PendingNotice]:
    """Give up the notices kept for longer than `MAX_AGE`. → the ones given up."""
    now = database.now()
    limit = parse_time(now)
    if limit is None:
        return []
    old = [pending for pending in owed_notices(database)
           if (kept := parse_time(pending.created_at)) is not None and limit - kept > MAX_AGE]
    if old:
        with database.transaction() as connection:
            for pending in old:
                pending_notice_rows.give_up(connection, pending.id, now)
    return old
