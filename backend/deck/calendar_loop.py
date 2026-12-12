"""The timer that reads the calendars of the books into the books, in the backend's own event loop. Every minute it looks at
each book that has a key file (`store/calendar_keys.py`) and reads it when `rules/calendar_schedule.py` says it is due. A book
with no key file is skipped, and the log says how many are, when the count changes. Started by `loops.start_loops()`.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import Callable, NamedTuple

from backend.deck.book_declaration import BookDeclaration
from backend.deck.rules import calendar_schedule
from backend.deck.rules.dates import parse_time
from backend.deck.service import calendar_service, calendar_sync_service
from backend.deck.service.calendar_sync_service import ChangeSource
from backend.deck.store import calendar_keys
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase
from backend.google_calendar.calendar_failure import CalendarFailure

logger = logging.getLogger(__name__)

# How often the loop looks whether a read of the calendars is due.
CALENDAR_CHECK_INTERVAL_SEC = 60.0


class BookCalendar(NamedTuple):
    """A declared book and the key file of its calendars (None when it has none)."""

    declaration: BookDeclaration
    key_file: Path | None


class PassReport(NamedTuple):
    """What one look at the books did: how many it read, and how many it skipped for having no key file."""

    read_count: int
    keyless_count: int


CalendarBooks = Callable[[], list[BookCalendar]]
OpenBook = Callable[[BookDeclaration], DeckDatabase]
Clock = Callable[[], datetime]


def declared_calendar_books() -> list[BookCalendar]:
    """Every declared book with the key file of its calendars (read again at each look)."""
    keys = calendar_keys.key_files()
    return [BookCalendar(book, keys.get(book.name)) for book in read_declarations().books]


def open_declared_book(declaration: BookDeclaration) -> DeckDatabase:
    return DeckDatabase.open(declaration.database_file)


def read_due_books(books: list[BookCalendar], now: datetime, reader: ChangeSource,
                   open_book: OpenBook = open_declared_book) -> PassReport:
    """Read each book that has a key file and whose read is due at `now`. A failure of one is logged by the read and does not
    stop the others."""
    read_count = 0
    for book in books:
        if book.key_file is None:
            continue
        database = open_book(book.declaration)
        try:
            tried_at = parse_time(calendar_service.book_state(database).tried_at)
            if not calendar_schedule.is_sync_due(now, tried_at):
                continue
            try:
                read_count += calendar_sync_service.sync_book(database, book.key_file, reader) is not None
            except CalendarFailure:
                pass  # benign: the read has logged the kind of failure
        finally:
            database.close()
    return PassReport(read_count, sum(1 for book in books if book.key_file is None))


async def calendar_loop(books: CalendarBooks = declared_calendar_books, *, reader: ChangeSource | None = None,
                        interval_sec: float = CALENDAR_CHECK_INTERVAL_SEC, clock: Clock = calendar_service.local_now,
                        open_book: OpenBook = open_declared_book) -> None:
    """Look every `interval_sec` seconds and read the books whose read is due."""
    logger.info("deck calendar loop started (interval=%ss)", interval_sec)
    reported_keyless: int | None = None
    try:
        while True:
            try:
                report = await asyncio.to_thread(
                    lambda: read_due_books(books(), clock(), reader or calendar_sync_service.shared_reader(), open_book))
                if report.keyless_count != reported_keyless:
                    logger.info("deck calendar: books without a key file=%d", report.keyless_count)
                    reported_keyless = report.keyless_count
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("deck calendar loop iteration failed")
            await asyncio.sleep(interval_sec)
    except asyncio.CancelledError:
        logger.info("deck calendar loop cancelled")
        raise
