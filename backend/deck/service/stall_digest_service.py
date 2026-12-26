"""The once-a-day look that makes the digests of what stands still (`rules/stall_digest.py`): at the first look of a day from `DIGEST_HOUR` on, one notice
of the kind `digest` for each recipient is kept, with the lines of the record that say what was told, all in one write. The looks themselves are kept as
`digest` lines that go to nobody and are marked delivered: the first one (`started`) says from when done rows are told, and one for each day (`day`) says
that the day's digests are made, so a backend that restarts makes no second one. Nothing is sent here. Used by `doors/stall_digest_door.py` and
`cli/deck_digest_preview.py`.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime

from backend.deck.item import Item
from backend.deck.notice import Notice
from backend.deck.pending_notice import PendingNotice
from backend.deck.rules.dates import local_day, parse_time
from backend.deck.rules.stall_digest import (
    READY_KEY, BookState, Digest, Finding, MachineOf, digests_of, findings_of, projects_no_longer_ready,
)
from backend.deck.rules.stall_digest_text import digest_body
from backend.deck.store import event_log, item_rows, pending_notice_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, NoticeKind
from backend.deck.writer import CHECK_WRITER

# The hour of this machine's time from which the day's digests are made.
DIGEST_HOUR = 9
# The words of the lines that keep the looks (they go to nobody).
_NOBODY = ""
_STARTED = "started"
_DAY = "day"


def make_digests(database: DeckDatabase, book: str, *, machine_of: MachineOf, at: str | None = None) -> list[PendingNotice]:
    """Look once at the book `book`. → the digests kept now, to be sent (none before `DIGEST_HOUR`, or once the day's are made). A recipient still
    owed an earlier digest gets no second one: what it holds waits for the next day."""
    now = database.stamp(at)
    with database.transaction() as connection:
        items = item_rows.list_all(connection)
        if not items:
            return []
        looks = [line for line in pending_notice_rows.lines_of(connection, NoticeKind.DIGEST) if line.notice.to == _NOBODY]
        if not looks:
            looks = [_keep_look(connection, items, _STARTED, now)]
        for item_id in projects_no_longer_ready(items, event_log.read(connection)):
            event_log.append(connection, item_id, now, CHECK_WRITER, EventKind.PATROLLED, {READY_KEY: False})
        today = local_day(now)
        if parse_time(now).astimezone().hour < DIGEST_HOUR or any(line.notice.detail == _DAY and local_day(line.created_at) == today for line in looks):
            return []
        owed = {line.notice.to for line in pending_notice_rows.list_open(connection) if line.notice.kind is NoticeKind.DIGEST}
        day = date.fromisoformat(today)
        state = read_state(connection, day, parse_time(looks[0].created_at), machine_of)
        kept = [_keep_digest(connection, digest, book, day, now) for digest in digests_of(findings_of(state)) if digest.to not in owed]
        _keep_look(connection, items, _DAY, now)
        return kept


def digests_now(connection: sqlite3.Connection, today: date, started_at: datetime, machine_of: MachineOf) -> list[Digest]:
    """The digests the book of `connection` would be told on `today`, nothing written. `started_at` is taken only for a book no look was at yet."""
    looks = [line for line in pending_notice_rows.lines_of(connection, NoticeKind.DIGEST) if line.notice.to == _NOBODY]
    since = parse_time(looks[0].created_at) if looks else started_at
    return digests_of(findings_of(read_state(connection, today, since, machine_of)))


def read_state(connection: sqlite3.Connection, today: date, started_at: datetime, machine_of: MachineOf) -> BookState:
    """What the judgement reads of the book of `connection`."""
    since = started_at.isoformat(timespec="seconds")
    return BookState(items=item_rows.list_all(connection), events=event_log.read(connection), done_times=event_log.done_times(connection),
                     given_up=pending_notice_rows.given_up_since(connection, NoticeKind.ASSIGNED, since), today=today,
                     started_at=started_at, machine_of=machine_of)


def _keep_digest(connection: sqlite3.Connection, digest: Digest, book: str, today: date, now: str) -> PendingNotice:
    """Keep the digest as owed, and the lines that say what it told."""
    for finding in digest.listed:
        _keep_told(connection, finding, now)
    notice = Notice(NoticeKind.DIGEST, digest.to, digest.listed[0].item_id, digest_body(digest, book, today))
    return PendingNotice(pending_notice_rows.add(connection, notice, now), notice, now)


def _keep_told(connection: sqlite3.Connection, finding: Finding, now: str) -> None:
    if finding.mark is not None:
        key, value = finding.mark
        event_log.append(connection, finding.item_id, now, CHECK_WRITER, EventKind.PATROLLED, {key: value})


def _keep_look(connection: sqlite3.Connection, items: list[Item], words: str, now: str) -> PendingNotice:
    """Keep that a look was taken: a line that goes to nobody, marked delivered at once. It hangs on a row, as every line of the table does
    (a row that is no standing row when there is one, since a standing row with no other trace may be cleared away)."""
    held = next((item for item in items if item.permanent_key is None), items[0])
    notice = Notice(NoticeKind.DIGEST, _NOBODY, held.id or 0, words)
    line = pending_notice_rows.add(connection, notice, now)
    pending_notice_rows.mark_delivered(connection, line, now)
    return PendingNotice(line, notice, now)
