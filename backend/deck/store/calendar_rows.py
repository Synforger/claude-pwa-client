"""Rows of `calendar_entries`, `calendar_syncs` and `calendar_book_sync`. Reads and writes the tables only: what an entry is
allowed to be is judged by `service/calendar_service.py`, and when a read is made by `rules/calendar_schedule.py`. A write
that takes an entry from a calendar never touches an entry that only Deck has. Used by the two calendar services.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Iterable

from backend.deck.calendar_entry import DECK_CALENDAR_ID, CalendarBookState, CalendarEntry, CalendarSyncState
from backend.google_calendar.calendar_attachment import CalendarAttachment
from backend.google_calendar.calendar_guest import CalendarGuest

#: What a calendar holds of an event besides its title and time, in the order `_content_of` and `_content_values` take them.
_CONTENT_COLUMNS = ("location", "description", "guests", "html_link", "organizer_name", "organizer_email", "meeting_url", "attachments")
_ENTRY_COLUMNS = ("calendar_entries.entry_id, calendar_entries.calendar_id, calendar_syncs.color, calendar_entries.title, "
                  "calendar_entries.starts_at, calendar_entries.ends_at, calendar_entries.all_day, "
                  "calendar_entries.recurring_event_id, calendar_entries.external_updated_at, calendar_entries.deck_only, "
                  "calendar_syncs.name, " + ", ".join(f"calendar_entries.{column}" for column in _CONTENT_COLUMNS))


def entries_within(connection: sqlite3.Connection, span_after: int, span_before: int) -> list[CalendarEntry]:
    """The entries whose span ends after `span_after` and starts before `span_before`, by their start."""
    rows = connection.execute(
        f"SELECT {_ENTRY_COLUMNS} FROM calendar_entries "
        "LEFT JOIN calendar_syncs ON calendar_syncs.calendar_id = calendar_entries.calendar_id "
        "WHERE calendar_entries.span_end > ? AND calendar_entries.span_start < ? "
        "ORDER BY calendar_entries.span_start, calendar_entries.span_end, calendar_entries.entry_id",
        (span_after, span_before),
    )
    return [CalendarEntry(*row[:6], bool(row[6]), row[7], row[8], bool(row[9]), calendar_name=row[10], **_content_of(row[11:]))
            for row in rows]


def _content_of(values: Iterable) -> dict:
    """What an entry holds of its calendar, as the keyword arguments of `CalendarEntry`, from the columns of `_CONTENT_COLUMNS`."""
    location, description, guests, html_link, organizer_name, organizer_email, meeting_url, attachments = values
    organizer = CalendarGuest(organizer_name, organizer_email, None) if organizer_name or organizer_email else None
    return dict(location=location, description=description, guests=_list_of(guests, CalendarGuest), html_link=html_link,
                organizer=organizer, meeting_url=meeting_url, attachments=_list_of(attachments, CalendarAttachment))


def _list_of(text: str | None, kind: type) -> tuple:
    """The items kept as JSON in a row; none for a row that has none or whose text is not a list of items."""
    try:
        return tuple(kind(*item) for item in json.loads(text)) if text else ()
    except (ValueError, TypeError):
        return ()


def _content_values(entry: CalendarEntry) -> tuple:
    """What `entry` holds of its calendar, as the values of `_CONTENT_COLUMNS` (an empty list is NULL)."""
    organizer = entry.organizer
    return (entry.location, entry.description, _json_of(entry.guests), entry.html_link, organizer.name if organizer else None,
            organizer.email if organizer else None, entry.meeting_url, _json_of(entry.attachments))


def _json_of(items: tuple) -> str | None:
    return json.dumps([list(item) for item in items], ensure_ascii=False) if items else None


def entry_times_of(connection: sqlite3.Connection, entry_id: str) -> tuple[str, str] | None:
    """The start and the end of the event with this id (the first one when several calendars hold the id), as the calendar gives them; None when no calendar of the book holds it."""
    row = connection.execute("SELECT starts_at, ends_at FROM calendar_entries WHERE entry_id = ? ORDER BY calendar_id LIMIT 1", (entry_id,)).fetchone()
    return (row[0], row[1]) if row is not None else None


def entry_title_of(connection: sqlite3.Connection, entry_id: str) -> str | None:
    """The title of the event with this id (the first one when several calendars hold the id); None when no calendar of the book holds it."""
    row = connection.execute("SELECT title FROM calendar_entries WHERE entry_id = ? ORDER BY calendar_id LIMIT 1", (entry_id,)).fetchone()
    return row[0] if row is not None else None


def has_entries(connection: sqlite3.Connection) -> bool:
    return connection.execute("SELECT 1 FROM calendar_entries LIMIT 1").fetchone() is not None


def put_synced_entry(connection: sqlite3.Connection, entry: CalendarEntry, span: tuple[int, int], at: str) -> None:
    """Keep an entry a calendar gives, over the one kept before under the same id. An entry only Deck has is left as it is."""
    connection.execute(
        "INSERT INTO calendar_entries (calendar_id, entry_id, title, starts_at, ends_at, all_day, recurring_event_id, "
        f"external_updated_at, deck_only, span_start, span_end, created_at, updated_at, {', '.join(_CONTENT_COLUMNS)}) "
        f"VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, {', '.join('?' for _ in _CONTENT_COLUMNS)}) "
        "ON CONFLICT(calendar_id, entry_id) DO UPDATE SET title = excluded.title, starts_at = excluded.starts_at, "
        "ends_at = excluded.ends_at, all_day = excluded.all_day, recurring_event_id = excluded.recurring_event_id, "
        "external_updated_at = excluded.external_updated_at, span_start = excluded.span_start, "
        f"span_end = excluded.span_end, updated_at = excluded.updated_at, {', '.join(f'{column} = excluded.{column}' for column in _CONTENT_COLUMNS)} "
        "WHERE calendar_entries.deck_only = 0",
        (entry.calendar_id, entry.entry_id, entry.title, entry.starts_at, entry.ends_at, int(entry.all_day),
         entry.recurring_event_id, entry.external_updated_at, span[0], span[1], at, at, *_content_values(entry)),
    )


def add_deck_entry(connection: sqlite3.Connection, entry: CalendarEntry, span: tuple[int, int], at: str) -> None:
    """Keep an entry only Deck has (the calendar `DECK_CALENDAR_ID`)."""
    connection.execute(
        "INSERT INTO calendar_entries (calendar_id, entry_id, title, starts_at, ends_at, all_day, recurring_event_id, "
        "external_updated_at, deck_only, span_start, span_end, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, 1, ?, ?, ?, ?)",
        (DECK_CALENDAR_ID, entry.entry_id, entry.title, entry.starts_at, entry.ends_at, int(entry.all_day),
         span[0], span[1], at, at),
    )


def remove_synced_entry(connection: sqlite3.Connection, calendar_id: str, entry_id: str) -> None:
    connection.execute("DELETE FROM calendar_entries WHERE calendar_id = ? AND entry_id = ? AND deck_only = 0",
                       (calendar_id, entry_id))


def remove_synced_entries_of(connection: sqlite3.Connection, calendar_id: str) -> None:
    connection.execute("DELETE FROM calendar_entries WHERE calendar_id = ? AND deck_only = 0", (calendar_id,))


def remove_calendars_except(connection: sqlite3.Connection, calendar_ids: Iterable[str]) -> None:
    """Let go of every calendar not in `calendar_ids` (the key's owner has left it): its entries and its sync state."""
    kept = [DECK_CALENDAR_ID, *calendar_ids]
    marks = ", ".join("?" for _ in kept)
    connection.execute(f"DELETE FROM calendar_entries WHERE deck_only = 0 AND calendar_id NOT IN ({marks})", kept)
    connection.execute(f"DELETE FROM calendar_syncs WHERE calendar_id NOT IN ({marks})", kept)


def sync_state_of(connection: sqlite3.Connection, calendar_id: str) -> CalendarSyncState | None:
    row = connection.execute(
        "SELECT calendar_id, color, sync_token, full_synced_at, synced_at, failed_reason, name FROM calendar_syncs "
        "WHERE calendar_id = ?", (calendar_id,)).fetchone()
    return None if row is None else CalendarSyncState(*row)


def save_sync_state(connection: sqlite3.Connection, state: CalendarSyncState) -> None:
    connection.execute(
        "INSERT INTO calendar_syncs (calendar_id, color, sync_token, full_synced_at, synced_at, failed_reason, name) "
        "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(calendar_id) DO UPDATE SET color = excluded.color, "
        "sync_token = excluded.sync_token, full_synced_at = excluded.full_synced_at, synced_at = excluded.synced_at, "
        "failed_reason = excluded.failed_reason, name = excluded.name", tuple(state))


def failed_calendar_count(connection: sqlite3.Connection) -> int:
    """How many calendars the last read of each could not read."""
    return connection.execute("SELECT COUNT(*) FROM calendar_syncs WHERE failed_reason IS NOT NULL").fetchone()[0]


def book_state(connection: sqlite3.Connection) -> CalendarBookState:
    row = connection.execute("SELECT tried_at, synced_at FROM calendar_book_sync WHERE id = 1").fetchone()
    return CalendarBookState(None, None) if row is None else CalendarBookState(row[0], row[1])


def save_book_tried(connection: sqlite3.Connection, at: str) -> None:
    connection.execute("INSERT INTO calendar_book_sync (id, tried_at) VALUES (1, ?) "
                       "ON CONFLICT(id) DO UPDATE SET tried_at = excluded.tried_at", (at,))


def save_book_synced(connection: sqlite3.Connection, at: str) -> None:
    connection.execute("INSERT INTO calendar_book_sync (id, tried_at, synced_at) VALUES (1, ?, ?) "
                       "ON CONFLICT(id) DO UPDATE SET synced_at = excluded.synced_at", (at, at))
