"""What Deck does on a timer, in one place: `start_loops()` starts it and gives back the tasks so that the backend can stop
them. For now that is the day's copy of each book file (`store/daily_backup.py`), checked every hour and made when the day
has none yet, and the reading of the calendars of each book that has a key file (`calendar_loop.py`). The backend calls
`start_loops()` once at start (`main.py` holds that one line). No new resident is added: the tasks run in the backend's own
loop.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Callable

from backend.deck import calendar_loop
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.daily_backup import copy_path, take_daily_copy

logger = logging.getLogger(__name__)

# How often the loop looks whether the day's copy is made.
BACKUP_CHECK_INTERVAL_SEC = 3600.0

BookFiles = Callable[[], list[Path]]


def declared_book_files() -> list[Path]:
    """The database file of every declared book (read again at each look, so a book declared later is copied too)."""
    return [book.database_file for book in read_declarations().books]


def copy_missing(book_files: BookFiles, day: date) -> list[Path]:
    """Make today's copy of each book file that exists and has none for `day`. → the copies made."""
    made: list[Path] = []
    for database_path in book_files():
        if database_path.is_file() and not copy_path(database_path, day).is_file():
            made.append(take_daily_copy(database_path, day))
    return made


async def backup_loop(book_files: BookFiles = declared_book_files, interval_sec: float = BACKUP_CHECK_INTERVAL_SEC) -> None:
    """Look every `interval_sec` seconds and make the day's copies that are missing."""
    logger.info("deck backup loop started (interval=%ss)", interval_sec)
    try:
        while True:
            try:
                made = await asyncio.to_thread(lambda: copy_missing(book_files, datetime.now().date()))
                if made:
                    logger.info("deck backup: %s", ", ".join(str(path) for path in made))
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("deck backup loop iteration failed")
            await asyncio.sleep(interval_sec)
    except asyncio.CancelledError:
        logger.info("deck backup loop cancelled")
        raise


def start_loops(book_files: BookFiles = declared_book_files,
                calendar_books: calendar_loop.CalendarBooks = calendar_loop.declared_calendar_books) -> list[asyncio.Task]:
    """Start Deck's timers in the running event loop. → their tasks, for the backend to cancel at stop. `book_files` lists
    the files to copy (every declared book's by default), `calendar_books` the books whose calendars are read."""
    return [asyncio.create_task(backup_loop(book_files)), asyncio.create_task(calendar_loop.calendar_loop(calendar_books))]
