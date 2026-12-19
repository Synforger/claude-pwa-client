"""Reading the entries of a book's calendars, and adding an entry only Deck has (a meeting no calendar holds). An entry added is
kept in the book, marked `deck_only`, and a read of Google's calendars never overwrites or deletes it. It reaches the CalDAV
calendar of the book (`caldav_loop.py`) by the patrol being asked to look at once. Used by `calendar_door.py`,
`calendar_loop.py` and the tests.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from backend.deck import caldav_wake
from backend.deck.calendar_entry import DECK_CALENDAR_ID, CalendarBookState, CalendarEntry
from backend.deck.refused import Refused
from backend.deck.rules import calendar_times
from backend.deck.rules.dates import parse_date, parse_time
from backend.deck.store import calendar_rows
from backend.deck.store.deck_database import DeckDatabase

ENTRY_ID_PREFIX = "deck-"


def add_deck_entry(database: DeckDatabase, *, title: str, starts_at: str, ends_at: str, all_day: bool = False) -> CalendarEntry:
    """Keep an entry only Deck has. `starts_at` and `ends_at` are times with an offset, or for `all_day` dates where the end
    is the day after the last one. A time with no offset is `invalid_time`. Raises `Refused` with `missing_field:title`,
    `invalid_time:starts_at`, `invalid_time:ends_at` or `end_before_start`."""
    codes = _faults(title, starts_at, ends_at, all_day)
    span = calendar_times.span_of(starts_at, ends_at, all_day)
    if codes or span is None:
        raise Refused(codes)
    entry = CalendarEntry(f"{ENTRY_ID_PREFIX}{uuid.uuid4().hex}", DECK_CALENDAR_ID, None, title.strip(), starts_at, ends_at,
                          all_day, None, None, True)
    with database.transaction() as connection:
        calendar_rows.add_deck_entry(connection, entry, span, database.now())
    caldav_wake.request_pass()
    return entry


def list_entries(database: DeckDatabase, window_start: datetime, window_end: datetime) -> list[CalendarEntry]:
    """The entries that reach into the window (two times with an offset), by their start."""
    margin = calendar_times.SPAN_MARGIN_SEC
    with database.reading() as connection:
        near = calendar_rows.entries_within(connection, int(window_start.timestamp()) - margin,
                                            int(window_end.timestamp()) + margin)
    return [entry for entry in near
            if calendar_times.overlaps(entry.starts_at, entry.ends_at, entry.all_day, window_start, window_end)]


def local_now() -> datetime:
    """The time on this machine now, in its time zone (what the schedule of the reads is judged by)."""
    return datetime.now().astimezone()


def has_entries(database: DeckDatabase) -> bool:
    with database.reading() as connection:
        return calendar_rows.has_entries(connection)


def unread_calendar_count(database: DeckDatabase) -> int:
    """How many calendars the last read of each could not read."""
    with database.reading() as connection:
        return calendar_rows.failed_calendar_count(connection)


def book_state(database: DeckDatabase) -> CalendarBookState:
    """When the book last tried to read its calendars, and when it last read them well."""
    with database.reading() as connection:
        return calendar_rows.book_state(connection)


def _faults(title: str, starts_at: str, ends_at: str, all_day: bool) -> list[str]:
    codes = [] if title.strip() else ["missing_field:title"]
    parse = parse_date if all_day else _parse_time_with_offset
    start, end = parse(starts_at), parse(ends_at)
    codes += [f"invalid_time:{name}" for name, value in (("starts_at", start), ("ends_at", end)) if value is None]
    if start is not None and end is not None and (end <= start if all_day else end < start):
        codes.append("end_before_start")
    return codes


def _parse_time_with_offset(text: str) -> datetime | None:
    """The moment of ISO 8601 text that names its offset; None for one with no offset (`parse_time` would read it as UTC)."""
    moment = parse_time(text)
    return moment if moment is not None and datetime.fromisoformat(text).tzinfo is not None else None
