"""The rows the CalDAV mirror needs: the events only Deck has, and the line that tells whether the last write to the calendar
outside went well (the sync row of the calendar `DECK_CALENDAR_ID`, in the form the reads of Google's calendars keep). Reads and
writes the tables only. Used by `service/caldav_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.calendar_entry import DECK_CALENDAR_ID, CalendarEntry, CalendarSyncState
from backend.deck.store import calendar_rows


def deck_entries(connection: sqlite3.Connection) -> list[CalendarEntry]:
    """Every event only Deck has, by its start."""
    rows = connection.execute("SELECT entry_id, title, starts_at, ends_at, all_day FROM calendar_entries WHERE deck_only = 1 "
                              "ORDER BY span_start, entry_id")
    return [CalendarEntry(entry_id, DECK_CALENDAR_ID, None, title, starts_at, ends_at, bool(all_day), None, None, True)
            for entry_id, title, starts_at, ends_at, all_day in rows]


def save_write_result(connection: sqlite3.Connection, failed_reason: str | None, at: str) -> None:
    """Note how the last write to the calendar outside went: the kind of failure, or None for a good one (then `at` is the time of
    the last good write)."""
    state = calendar_rows.sync_state_of(connection, DECK_CALENDAR_ID) or CalendarSyncState(DECK_CALENDAR_ID, None, None, None, None, None)
    calendar_rows.save_sync_state(connection, state._replace(failed_reason=failed_reason,
                                                             synced_at=at if failed_reason is None else state.synced_at))
