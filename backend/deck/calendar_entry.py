"""What Deck keeps of the calendars: an entry (an event of a calendar kept here, or one that only Deck has), the sync state of
each calendar, and when a book last tried to read its calendars. Used by `store/calendar_rows.py` and by the services and the
door of the calendar.
"""
from __future__ import annotations

from typing import NamedTuple

from backend.google_calendar.calendar_attachment import CalendarAttachment
from backend.google_calendar.calendar_guest import CalendarGuest

#: The calendar an entry that only Deck has belongs to. It is no id Google gives a calendar, so a sync never meets it.
DECK_CALENDAR_ID = "deck"


class CalendarEntry(NamedTuple):
    """One event of a calendar. `starts_at` and `ends_at` are as the calendar gives them: a time with its offset, or for an
    entry of whole days a date, where `ends_at` is the day after the last one. `deck_only` marks an entry no calendar has: a
    sync neither overwrites nor deletes it. The rest is what the calendar holds of the event, empty where it holds nothing (and for an
    entry only Deck has): `location`, `description` (plain text), `guests`, `html_link` (the address of the event in the calendar's own
    page), `calendar_name` (the name of the calendar it is in), `organizer` (a guest with no answer), `meeting_url` (the address that
    joins its video meeting) and `attachments`."""

    entry_id: str
    calendar_id: str
    color: str | None
    title: str
    starts_at: str
    ends_at: str
    all_day: bool
    recurring_event_id: str | None
    external_updated_at: str | None
    deck_only: bool
    location: str | None = None
    description: str | None = None
    guests: tuple[CalendarGuest, ...] = ()
    html_link: str | None = None
    calendar_name: str | None = None
    organizer: CalendarGuest | None = None
    meeting_url: str | None = None
    attachments: tuple[CalendarAttachment, ...] = ()


class CalendarSyncState(NamedTuple):
    """What is kept to read one calendar again by its changes: the token of the last read, when the last full read and the
    last good read were made, the kind of failure of the last read (None when it was good) and the name of the calendar."""

    calendar_id: str
    color: str | None
    sync_token: str | None
    full_synced_at: str | None
    synced_at: str | None
    failed_reason: str | None
    name: str | None = None


class CalendarBookState(NamedTuple):
    """When the book last tried to read its calendars, and when it last read them well (None for never)."""

    tried_at: str | None
    synced_at: str | None
