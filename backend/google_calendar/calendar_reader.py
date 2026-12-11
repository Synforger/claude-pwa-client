"""Reads the events of every calendar of the key's owner between two times. Used by `backend/routes/calendar_events.py`.

The requests run in threads, a few calendars at a time, so the event loop waits on none of them. One calendar that cannot
be read fails the whole read: a list with a calendar missing would show a busy time as free. Each read leaves one log
line, with counts or the kind of the failure, and nothing an event or a calendar says.
"""
from __future__ import annotations

import asyncio
import logging
import time
import urllib.parse
from pathlib import Path
from typing import NamedTuple

from backend.google_calendar import google_transport
from backend.google_calendar.access_tokens import AccessTokens
from backend.google_calendar.calendar_event import CalendarEvent, event_of
from backend.google_calendar.calendar_failure import CalendarFailure

logger = logging.getLogger(__name__)

#: How many calendars are read at the same time.
MAX_READS_AT_ONCE = 4
#: The most items Google gives in one answer, of the list of calendars and of a calendar's events.
CALENDARS_PER_PAGE = 250
EVENTS_PER_PAGE = 2500
#: A list that goes on past this many answers is taken for a broken one.
MAX_PAGES = 20


class _Calendar(NamedTuple):
    id: str
    color: str | None


class CalendarReader:
    """The calendars of the owners of the key files it is asked with."""

    def __init__(self, tokens: AccessTokens | None = None) -> None:
        self._tokens = tokens or AccessTokens()

    async def load(self, credentials_file: Path, time_min: str, time_max: str) -> list[CalendarEvent]:
        """The events of every calendar of the key in `credentials_file` that reach into `time_min`..`time_max` (times
        with their offsets), calendar by calendar. Raises `CalendarFailure`."""
        started = time.monotonic()
        try:
            calendars = await asyncio.to_thread(self._load_calendars, credentials_file)
            slots = asyncio.Semaphore(MAX_READS_AT_ONCE)

            async def load_one(calendar: _Calendar) -> list[CalendarEvent]:
                async with slots:
                    return await asyncio.to_thread(self._load_events, credentials_file, calendar, time_min, time_max)

            per_calendar = await asyncio.gather(*(load_one(calendar) for calendar in calendars))
        except CalendarFailure as failure:
            logger.warning("calendar: unreachable reason=%s", failure.reason)
            raise
        except Exception as error:
            # the message of an error can hold what Google answered, so its kind alone is written
            reason = f"error_{type(error).__name__}"
            logger.warning("calendar: unreachable reason=%s", reason)
            raise CalendarFailure(reason) from None
        events = [event for part in per_calendar for event in part]
        logger.info("calendar: calendars=%d events=%d ms=%d", len(calendars), len(events),
                    round((time.monotonic() - started) * 1000))
        return events

    def _load_calendars(self, credentials_file: Path) -> list[_Calendar]:
        items = self._load_items(credentials_file, "/users/me/calendarList", {
            "maxResults": str(CALENDARS_PER_PAGE),
            "fields": "nextPageToken,items(id,backgroundColor)",
        })
        return [_Calendar(item["id"], item.get("backgroundColor")) for item in items]

    def _load_events(self, credentials_file: Path, calendar: _Calendar, time_min: str,
                     time_max: str) -> list[CalendarEvent]:
        items = self._load_items(credentials_file, f"/calendars/{urllib.parse.quote(calendar.id, safe='')}/events", {
            "singleEvents": "true",
            "orderBy": "startTime",
            "timeMin": time_min,
            "timeMax": time_max,
            "maxResults": str(EVENTS_PER_PAGE),
            # only what the screen shows is asked for: no description, place or guest of an event reaches this machine
            "fields": "nextPageToken,items(id,summary,start,end)",
        })
        return [event for event in (event_of(item, calendar.color) for item in items) if event is not None]

    def _load_items(self, credentials_file: Path, path: str, query: dict[str, str]) -> list:
        items: list = []
        page: dict[str, str] = {}
        for _ in range(MAX_PAGES):
            answer = self._load_page(credentials_file, path, {**query, **page})
            items.extend(answer.get("items", []))
            if not answer.get("nextPageToken"):
                return items
            page = {"pageToken": answer["nextPageToken"]}
        raise CalendarFailure("api_too_many_pages")

    def _load_page(self, credentials_file: Path, path: str, query: dict[str, str]) -> dict:
        try:
            return google_transport.get_json(path, query, self._tokens.load(credentials_file))
        except CalendarFailure as failure:
            if failure.status != 401:
                raise
        # a token Google took back before its end: one new token, one more try
        self._tokens.remove(credentials_file)
        return google_transport.get_json(path, query, self._tokens.load(credentials_file))
