"""The answer of the calendar doors (`/deck/calendar` for a tab, `/deck/operator/calendar` for the screen), read from the
entries a book keeps: the events between two times, and how many calendars could not be read. The first read after the screen
is opened reads the calendars again when the book's last try is old (`rules/calendar_schedule.py`), so what the screen shows is
no older than that; when that read fails the book's own entries are shown. A book that has a key file and was never read well
answers `calendar_unreachable` at every open, whether this open tried a read or not (a try a minute ago, or a read of the
timer that failed, leaves the book as unread as before), so the screen can tell "no events" from "never read". The errors are
those of `/calendar/events`. The answer is `no-store`. Called by the routes of Deck with the book the tab uses; the screen of the
operator reads every book at once (`read_calendars`), each book answering for itself.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException, Response

from backend._common.errors import raise_error
from backend.deck.book_declaration import BookDeclaration
from backend.deck.calendar_entry import CalendarEntry
from backend.deck.rules import calendar_schedule, calendar_times
from backend.deck.rules.dates import parse_time
from backend.deck.service import calendar_service, calendar_sync_service
from backend.deck.service.calendar_sync_service import ChangeSource
from backend.deck.store import calendar_keys
from backend.deck.store.deck_database import DeckDatabase
from backend.google_calendar.calendar_failure import CalendarFailure


async def read_calendar(response: Response, book: str, database: DeckDatabase, time_from: str, time_to: str, *,
                        reader: ChangeSource | None = None, now: datetime | None = None) -> dict:
    """The events of the book `book` between `time_from` and `time_to` (ISO 8601 times with their offsets, 62 days apart at
    most). → `{"events": [{"id", "color", "title", "start", "end", "all_day", "location", "description", "guests", "calendar_name",
    "html_link", "organizer", "meeting_url", "attachments"}], "unread_calendars": 0}`"""
    window = _window_of(time_from, time_to)
    entries, unread = await _read_book(book, database, window, reader, now)
    response.headers["Cache-Control"] = "no-store"
    return {"events": [_event_of(entry) for entry in entries], "unread_calendars": unread}


async def read_calendars(response: Response, books: list[tuple[BookDeclaration, DeckDatabase]], time_from: str, time_to: str, *,
                         reader: ChangeSource | None = None, now: datetime | None = None) -> dict:
    """The events of every book in `books` between two times, merged, each event with the `book` it is of. A book that cannot be
    read does not fail the others: its line in `books` carries the code it would have answered with alone (`calendar_not_configured`,
    `calendar_unreachable`), so the screen tells a book with no calendar from one it could not read.
    → `{"events": [{..., "book"}], "unread_calendars": total, "books": [{"book", "unread_calendars", "error": code | None}]}`"""
    window = _window_of(time_from, time_to)
    answers = await asyncio.gather(*(_read_book_or_code(book.name, database, window, reader, now) for book, database in books))
    response.headers["Cache-Control"] = "no-store"
    events: list[dict] = []
    for (book, _), (entries, unread, error) in zip(books, answers):
        events.extend({**_event_of(entry), "book": book.name} for entry in entries)
    return {"events": events, "unread_calendars": sum(unread for _, unread, _ in answers),
            "books": [{"book": book.name, "unread_calendars": unread, "error": error}
                      for (book, _), (_, unread, error) in zip(books, answers)]}


def _window_of(time_from: str, time_to: str) -> tuple[datetime, datetime]:
    window = calendar_times.parse_range(time_from, time_to)
    if window is None:
        raise_error(400, "calendar_bad_range", "予定を読む期間が正しくありません")
    return window


async def _read_book(book: str, database: DeckDatabase, window: tuple[datetime, datetime], reader: ChangeSource | None,
                     now: datetime | None) -> tuple[list[CalendarEntry], int]:
    """The entries of the book in the window and how many of its calendars could not be read; the errors of the door otherwise."""
    key_file = calendar_keys.key_file_of(book)
    if key_file is None and not await asyncio.to_thread(calendar_service.has_entries, database):
        raise_error(404, "calendar_not_configured", "この段の暦はまだ繋がっていません")
    if key_file is not None:
        await _read_again_when_old(database, key_file, reader, now or calendar_service.local_now())
        if (await asyncio.to_thread(calendar_service.book_state, database)).synced_at is None:
            raise_error(502, "calendar_unreachable", "予定を読めません")
    entries = await asyncio.to_thread(calendar_service.list_entries, database, *window)
    unread = await asyncio.to_thread(calendar_service.unread_calendar_count, database)
    return entries, unread


async def _read_book_or_code(book: str, database: DeckDatabase, window: tuple[datetime, datetime], reader: ChangeSource | None,
                             now: datetime | None) -> tuple[list[CalendarEntry], int, str | None]:
    """`_read_book` with the failure of the book as the code it came with (nothing to show and nothing unread for such a book)."""
    try:
        entries, unread = await _read_book(book, database, window, reader, now)
    except HTTPException as failure:
        return [], 0, failure.detail["code"]
    return entries, unread, None


async def _read_again_when_old(database: DeckDatabase, key_file: Path, reader: ChangeSource | None, now: datetime) -> None:
    """Read the book's calendars when its last try is old. A failure is left to the log of the read, and to the state of the book
    that the caller looks at after: a read that another thread is running gives nothing here either."""
    state = await asyncio.to_thread(calendar_service.book_state, database)
    if not calendar_schedule.is_refresh_on_open_due(now, parse_time(state.tried_at)):
        return
    try:
        await asyncio.to_thread(calendar_sync_service.sync_book, database, key_file,
                                reader or calendar_sync_service.shared_reader())
    except CalendarFailure:
        pass  # benign: the read has logged the kind of failure, and the book's state says it was never read well


def _event_of(entry: CalendarEntry) -> dict:
    return {"id": entry.entry_id, "color": entry.color, "title": entry.title, "start": entry.starts_at, "end": entry.ends_at,
            "all_day": entry.all_day, "location": entry.location, "description": entry.description,
            "guests": [{"name": guest.name, "email": guest.email, "response": guest.response} for guest in entry.guests],
            "calendar_name": entry.calendar_name, "html_link": entry.html_link,
            "organizer": {"name": entry.organizer.name, "email": entry.organizer.email} if entry.organizer else None,
            "meeting_url": entry.meeting_url, "attachments": [{"title": item.title, "url": item.url} for item in entry.attachments]}
