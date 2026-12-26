"""What Deck does on a timer, in one place: `start_loops()` starts it and gives back the tasks so that the backend can stop
them. That is the day's copy of each book file (`store/daily_backup.py`), checked every hour and made when the day has none
yet, and the patrol that sends again the notices still owed to tabs (`doors/notice_sender.py`), once soon after the start and
then every few minutes, the reading of the calendars of each book that has a key file (`calendar_loop.py`) and the writing of Deck's own
events to the CalDAV calendar of each book that has a CalDAV key file (`caldav_loop.py`) and the push to the operator's device of what is new
in "your turn" or done (`push_loop.py`), and the look at the requests made for the operator (`check_loop.py`: those whose `done_check` holds are closed, those open the day after their due are asked about), and the one look after the start that tells the tabs what a deploy changed (`after_deploy`). The backend
calls `start_loops()` once at start (`main.py` holds that one line). No new resident is added: the tasks run in the backend's
own loop.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Awaitable, Callable

from backend.deck import caldav_loop, calendar_loop, check_loop, push_loop
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors.yardstick import Yardstick
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.daily_backup import ensure_daily_copy
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.open_book import open_declared

logger = logging.getLogger(__name__)

# How often the loop looks whether the day's copy is made.
BACKUP_CHECK_INTERVAL_SEC = 3600.0
# How long after the start the patrol first looks (the tabs of the backend are known by then), and how often it looks after.
NOTICE_FIRST_LOOK_SEC = 30.0
NOTICE_PATROL_INTERVAL_SEC = 300.0

BookFiles = Callable[[], list[Path]]
# What the patrol does at each look: send again what is owed. → how many notices were delivered.
ResendNotices = Callable[[], Awaitable[int]]


def _open_with_yardstick(declaration: BookDeclaration) -> DeckDatabase:
    """A book file opened for a look of the calendar loop: the step that turns dollars into % finds the yardstick if the file still needs it."""
    return open_declared(declaration, scale_source=Yardstick.read)


def declared_book_files() -> list[Path]:
    """The database file of every declared book (read again at each look, so a book declared later is copied too)."""
    return [book.database_file for book in read_declarations().books]


def copy_missing(book_files: BookFiles, day: date) -> list[Path]:
    """Make today's copy of each book file that exists and has none for `day`. → the copies made."""
    made: list[Path] = []
    for database_path in book_files():
        if database_path.is_file() and (copy := ensure_daily_copy(database_path, day)) is not None:
            made.append(copy)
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


async def resend_owed_notices() -> int:
    """Make the day's digests of what stands still where they are due (`doors/stall_digest_door.py`), send again the notices owed in every declared book, and tell the tab that put a row or an entry forward of one that has stopped fitting the rules since the last look
    (a parent that closed: `doors/follow_notice.py`, which says each fault once). The mouths are loaded here, when first needed. → how many notices were delivered."""
    from backend.deck.doors.follow_notice import follow_books  # noqa: PLC0415
    from backend.deck.doors.notice_sender import resend_owed  # noqa: PLC0415
    from backend.deck.doors.stall_digest_door import make_in_books  # noqa: PLC0415
    await make_in_books()
    delivered = await resend_owed()
    await follow_books()
    return delivered


async def after_deploy() -> int:
    """What Deck does once after the backend starts, which is when a deploy takes effect: tell the tabs of the changes of Deck it has not told yet (`doors/change_notice.py`), then tell the
    owners of the rows that no longer fit the rules (`doors/follow_notice.py`). → how many notices it kept or delivered."""
    from backend.deck.doors import change_notice, follow_notice  # noqa: PLC0415
    return await change_notice.announce() + await follow_notice.follow_books()


async def look_in_declared_books() -> int:
    """One look of the push to the operator's device in every declared book (the mouths are loaded here, when first needed).
    → how many lines it told."""
    from backend.deck.doors import push_look, push_sender  # noqa: PLC0415
    books = await asyncio.to_thread(push_look.declared_open_books)
    return await push_look.look_for_pushes(books, push_sender.send_deck_push, enabled=push_sender.is_enabled())


async def look_at_requests() -> int:
    """One look at the requests made for the operator in every declared book (the mouth is loaded here, when first needed): those whose `done_check` holds are closed, those open the day after
    their due are asked about. → how many it closed or asked about."""
    from backend.deck.doors import check_door  # noqa: PLC0415
    return await check_door.look_in_books()


async def deploy_pass(follow: Callable[[], Awaitable[int]] = after_deploy, first_look_sec: float = NOTICE_FIRST_LOOK_SEC) -> None:
    """Look once, `first_look_sec` after the start (the tabs of the backend are known by then): `follow` is what a deploy owes the tabs."""
    try:
        await asyncio.sleep(first_look_sec)
        done = await follow()
        if done:
            logger.info("deck after deploy: %d notices", done)
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("deck after deploy failed")


async def notice_loop(resend: ResendNotices = resend_owed_notices, first_look_sec: float = NOTICE_FIRST_LOOK_SEC,
                      interval_sec: float = NOTICE_PATROL_INTERVAL_SEC) -> None:
    """Look after `first_look_sec`, then every `interval_sec` seconds, and send again what is owed to tabs."""
    logger.info("deck notice patrol started (first look in %ss, then every %ss)", first_look_sec, interval_sec)
    try:
        await asyncio.sleep(first_look_sec)
        while True:
            try:
                delivered = await resend()
                if delivered:
                    logger.info("deck notice patrol: %d delivered", delivered)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("deck notice patrol iteration failed")
            await asyncio.sleep(interval_sec)
    except asyncio.CancelledError:
        logger.info("deck notice patrol cancelled")
        raise


def start_loops(book_files: BookFiles = declared_book_files, resend: ResendNotices = resend_owed_notices,
                calendar_books: calendar_loop.CalendarBooks = calendar_loop.declared_calendar_books,
                caldav_books: caldav_loop.CaldavBooks = caldav_loop.declared_caldav_books,
                push_look: push_loop.Look = look_in_declared_books, follow: Callable[[], Awaitable[int]] = after_deploy,
                check: check_loop.LookInBooks = look_at_requests) -> list[asyncio.Task]:
    """Start Deck's timers in the running event loop. → their tasks, for the backend to cancel at stop. `book_files` lists
    the files to copy (every declared book's by default); `resend` sends the owed notices again; `calendar_books` lists the
    books whose calendars are read; `caldav_books` lists the books whose CalDAV calendar is written; `push_look` tells the operator's device what is new; `follow` is what a deploy owes the tabs (once after the start); `check` is the look at the requests made for the operator."""
    return [asyncio.create_task(backup_loop(book_files)), asyncio.create_task(notice_loop(resend)),
            asyncio.create_task(calendar_loop.calendar_loop(calendar_books, open_book=_open_with_yardstick)),
            asyncio.create_task(caldav_loop.caldav_loop(caldav_books, open_book=_open_with_yardstick)),
            asyncio.create_task(push_loop.push_loop(push_look)), asyncio.create_task(check_loop.check_loop(check)),
            asyncio.create_task(deploy_pass(follow))]
