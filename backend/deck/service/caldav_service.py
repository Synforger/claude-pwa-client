"""Writing the events only Deck has into the CalDAV calendar of a book (`backend/caldav/`), and noting in the book how it went:
the sync row of the calendar `deck` keeps the kind of the last failure (`caldav_unreachable`, `caldav_refused`) or none. The
events stay in the book whatever the server says; the next look makes the calendar the same. One write of a book at a time. Each
write leaves one log line, with counts and the kind of failure, and never an address, a name, a password or an event's words.
Used by `caldav_loop.py`.
"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Callable

from backend.caldav import UNREACHABLE, CalDavCalendar, CalDavEvent, CalDavFailure, CalDavKey, MirrorReport, mirror, read_key
from backend.deck.store import caldav_rows
from backend.deck.store.deck_database import DeckDatabase

logger = logging.getLogger(__name__)

CalendarOf = Callable[[CalDavKey], CalDavCalendar]

_running_guard = threading.Lock()
_running: dict[str, threading.Lock] = {}


def wanted_events(database: DeckDatabase) -> list[CalDavEvent]:
    """The events the calendar outside must hold: every event only Deck has."""
    with database.reading() as connection:
        entries = caldav_rows.deck_entries(connection)
    return [CalDavEvent(entry.entry_id, entry.title, entry.starts_at, entry.ends_at, entry.all_day) for entry in entries]


def mirror_book(database: DeckDatabase, key_file: Path, *, calendar_of: CalendarOf = CalDavCalendar) -> MirrorReport | None:
    """Make the CalDAV calendar of the key in `key_file` hold the events only Deck has. → what was done; None when another write
    of the same book is running. Raises `CalDavFailure` (after noting its kind in the book)."""
    with _running_guard:
        running = _running.setdefault(database.path, threading.Lock())
    if not running.acquire(blocking=False):
        return None
    started = time.monotonic()
    try:
        report = _mirror(database, key_file, calendar_of)
    finally:
        running.release()
    logger.info("deck caldav: put=%d deleted=%d kept=%d ms=%d", *report, round((time.monotonic() - started) * 1000))
    return report


def _mirror(database: DeckDatabase, key_file: Path, calendar_of: CalendarOf) -> MirrorReport:
    try:
        report = mirror(calendar_of(read_key(key_file)), wanted_events(database))
    except CalDavFailure as failure:
        _note(database, failure.reason)
        logger.warning("deck caldav: failed reason=%s detail=%s", failure.reason, failure.detail)
        raise
    except Exception as error:
        # the message of an error can hold an address, so its kind alone is written
        failure = CalDavFailure(UNREACHABLE, f"error_{type(error).__name__}")
        _note(database, failure.reason)
        logger.warning("deck caldav: failed reason=%s detail=%s", failure.reason, failure.detail)
        raise failure from None
    _note(database, None)
    return report


def _note(database: DeckDatabase, failed_reason: str | None) -> None:
    with database.transaction() as connection:
        caldav_rows.save_write_result(connection, failed_reason, database.now())
