"""The timer that writes the events only Deck has into the CalDAV calendar of each book, in the backend's own event loop. It looks
at each book that has a key file (`store/caldav_keys.py`) every ten minutes, and at once when `caldav_wake.request_pass` asks:
the calendar outside is read, an event Deck does not have is deleted and one that is missing or different is put again. A book
with no key file is skipped, and the log says how many are, when the count changes. Started by `loops.start_loops()`.
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Callable, NamedTuple

from backend.caldav import CalDavCalendar, CalDavFailure
from backend.deck import caldav_wake
from backend.deck.book_declaration import BookDeclaration
from backend.deck.service import caldav_service
from backend.deck.service.caldav_service import CalendarOf
from backend.deck.store import caldav_keys
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase

logger = logging.getLogger(__name__)

# How often the loop looks at the calendars outside when nothing asks it to sooner.
CALDAV_PATROL_INTERVAL_SEC = 600.0


class CaldavBook(NamedTuple):
    """A declared book and the key file of its CalDAV calendar (None when it has none)."""

    declaration: BookDeclaration
    key_file: Path | None


class PassReport(NamedTuple):
    """What one look did: how many books it wrote, how many failed, and how many it skipped for having no key file."""

    written_count: int
    failed_count: int
    keyless_count: int


CaldavBooks = Callable[[], list[CaldavBook]]
OpenBook = Callable[[BookDeclaration], DeckDatabase]


def declared_caldav_books() -> list[CaldavBook]:
    """Every declared book with the key file of its CalDAV calendar (read again at each look)."""
    return [CaldavBook(book, caldav_keys.key_file_of(book.name)) for book in read_declarations().books]


def write_books(books: list[CaldavBook], open_book: OpenBook, calendar_of: CalendarOf = CalDavCalendar) -> PassReport:
    """Write each book that has a key file. A failure of one is logged by the write and does not stop the others."""
    written_count = failed_count = 0
    for book in books:
        if book.key_file is None:
            continue
        database = open_book(book.declaration)
        try:
            written_count += caldav_service.mirror_book(database, book.key_file, calendar_of=calendar_of) is not None
        except CalDavFailure:
            failed_count += 1  # benign: the write has logged the kind of failure and noted it in the book
        finally:
            database.close()
    return PassReport(written_count, failed_count, sum(1 for book in books if book.key_file is None))


async def caldav_loop(books: CaldavBooks = declared_caldav_books, *, open_book: OpenBook,
                      interval_sec: float = CALDAV_PATROL_INTERVAL_SEC, calendar_of: CalendarOf = CalDavCalendar) -> None:
    """Look at once, then after `interval_sec` seconds or when a change asks, and write the books that have a key file."""
    logger.info("deck caldav loop started (interval=%ss)", interval_sec)
    wake = caldav_wake.subscribe()
    reported_keyless: int | None = None
    try:
        while True:
            wake.clear()
            try:
                report = await asyncio.to_thread(lambda: write_books(books(), open_book, calendar_of))
                if report.keyless_count != reported_keyless:
                    logger.info("deck caldav: books without a key file=%d", report.keyless_count)
                    reported_keyless = report.keyless_count
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("deck caldav loop iteration failed")
            try:
                await asyncio.wait_for(wake.wait(), interval_sec)
            except asyncio.TimeoutError:
                pass  # benign: no change asked for a look, so the interval has run out and the next look is due
    except asyncio.CancelledError:
        logger.info("deck caldav loop cancelled")
        raise
