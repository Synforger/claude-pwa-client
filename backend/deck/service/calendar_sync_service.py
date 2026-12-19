"""Reading a book's calendars from Google and keeping them in the book: for each calendar of the key, the changes since the
last read (a full read when there is no token, when Google refuses it, or when the last full read is old), written in one
transaction together with the new token. An entry only Deck has is never touched. A calendar that cannot be read is left as
it was and noted, so that one broken subscription hides none of the others; the read as a whole fails when the key cannot be
used, when the list of calendars cannot be read, or when not one calendar can. One read of a book at a time. Each read leaves
one log line, with counts and the kinds of failure, and nothing an event or a calendar says. Used by `calendar_loop.py` and
`calendar_door.py`.
"""
from __future__ import annotations

import logging
import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import NamedTuple, Protocol

from backend.deck.calendar_entry import CalendarEntry, CalendarSyncState
from backend.deck.rules import calendar_schedule, calendar_times
from backend.deck.rules.dates import parse_time
from backend.deck.store import calendar_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.google_calendar.calendar_change import CalendarChange
from backend.google_calendar.calendar_failure import CalendarFailure
from backend.google_calendar.calendar_reader import API_REASON_PREFIX
from backend.google_calendar.change_reader import CalendarSource, ChangeRead, ChangeReader

logger = logging.getLogger(__name__)


class ChangeSource(Protocol):
    """What a read needs of Google: `ChangeReader`, or a stand-in in a test."""

    def list_calendars(self, credentials_file: Path) -> list[CalendarSource]: ...

    def read_changes(self, credentials_file: Path, calendar_id: str, sync_token: str | None, time_min: str,
                     time_max: str) -> ChangeRead: ...


class SyncReport(NamedTuple):
    """What one read did: how many calendars the key has, how many could not be read, how many were read in full, and how many
    changes were kept or removed."""

    calendar_count: int
    unread_count: int
    full_count: int
    change_count: int


_reader: ChangeReader | None = None
_running_guard = threading.Lock()
_running: dict[str, threading.Lock] = {}


def shared_reader() -> ChangeReader:
    """The one reader the loop and the door share, so that they share the access tokens it keeps."""
    global _reader
    with _running_guard:
        if _reader is None:
            _reader = ChangeReader()
        return _reader


def sync_book(database: DeckDatabase, credentials_file: Path, reader: ChangeSource) -> SyncReport | None:
    """Read the calendars of the key in `credentials_file` into the book. → what was done; None when another read of the
    same book is running. Raises `CalendarFailure`."""
    with _running_guard:
        running = _running.setdefault(database.path, threading.Lock())
    if not running.acquire(blocking=False):
        return None
    started = time.monotonic()
    try:
        with database.transaction() as connection:
            calendar_rows.save_book_tried(connection, database.now())
        report = _read_all(database, credentials_file, reader)
    except CalendarFailure as failure:
        logger.warning("deck calendar: unreachable reason=%s", failure.reason)
        raise
    except Exception as error:
        # the message of an error can hold what Google answered, so its kind alone is written
        reason = f"error_{type(error).__name__}"
        logger.warning("deck calendar: unreachable reason=%s", reason)
        raise CalendarFailure(reason) from None
    finally:
        running.release()
    logger.log(logging.WARNING if report.unread_count else logging.INFO,
               "deck calendar: calendars=%d unread=%d full=%d changes=%d ms=%d", report.calendar_count, report.unread_count,
               report.full_count, report.change_count, round((time.monotonic() - started) * 1000))
    return report


def _read_all(database: DeckDatabase, credentials_file: Path, reader: ChangeSource) -> SyncReport:
    calendars = reader.list_calendars(credentials_file)
    now = _now_of(database)
    unread: list[CalendarFailure] = []
    full_count = change_count = 0
    for calendar in calendars:
        try:
            read = _read_calendar(database, credentials_file, reader, calendar, now)
        except CalendarFailure as failure:
            if not failure.reason.startswith(API_REASON_PREFIX):
                raise
            _note_failure(database, calendar, failure.reason)
            unread.append(failure)
            continue
        full_count += int(read.full)
        change_count += len(read.changes)
    if unread and len(unread) == len(calendars):
        raise unread[0]
    with database.transaction() as connection:
        calendar_rows.remove_calendars_except(connection, (calendar.id for calendar in calendars))
        calendar_rows.save_book_synced(connection, database.now())
    return SyncReport(len(calendars), len(unread), full_count, change_count)


def _read_calendar(database: DeckDatabase, credentials_file: Path, reader: ChangeSource, calendar: CalendarSource,
                   now: datetime) -> ChangeRead:
    with database.reading() as connection:
        state = calendar_rows.sync_state_of(connection, calendar.id)
    full_synced_at = parse_time(state.full_synced_at) if state is not None else None
    token = None if state is None or calendar_schedule.is_full_sync_due(now, full_synced_at) else state.sync_token
    time_min, time_max = calendar_schedule.full_sync_range(now)
    read = reader.read_changes(credentials_file, calendar.id, token, time_min, time_max)
    at = database.now()
    with database.transaction() as connection:
        if read.full:
            calendar_rows.remove_synced_entries_of(connection, calendar.id)
        for change in read.changes:
            _keep(connection, calendar, change, at)
        calendar_rows.save_sync_state(connection, CalendarSyncState(
            calendar.id, calendar.color, read.next_sync_token,
            at if read.full else (state.full_synced_at if state is not None else None), at, None, calendar.name))
    return read


def _keep(connection: sqlite3.Connection, calendar: CalendarSource, change: CalendarChange, at: str) -> None:
    if change.deleted:
        calendar_rows.remove_synced_entry(connection, calendar.id, change.id)
        return
    span = calendar_times.span_of(change.start, change.end, change.all_day)
    if span is None:
        calendar_rows.remove_synced_entry(connection, calendar.id, change.id)
        return
    entry = CalendarEntry(change.id, calendar.id, calendar.color, change.title, change.start, change.end, change.all_day,
                          change.recurring_event_id, change.updated, False, change.location, change.description, change.guests,
                          change.html_link, calendar.name, change.organizer, change.meeting_url, change.attachments)
    calendar_rows.put_synced_entry(connection, entry, span, at)


def _note_failure(database: DeckDatabase, calendar: CalendarSource, reason: str) -> None:
    """Note that a calendar could not be read, and keep what is known of it (its token, so the next read can go on by change)."""
    with database.transaction() as connection:
        state = calendar_rows.sync_state_of(connection, calendar.id) or CalendarSyncState(calendar.id, calendar.color, None, None,
                                                                                         None, None)
        calendar_rows.save_sync_state(connection, state._replace(color=calendar.color, name=calendar.name, failed_reason=reason))


def _now_of(database: DeckDatabase) -> datetime:
    return (parse_time(database.now()) or datetime.now().astimezone()).astimezone()
