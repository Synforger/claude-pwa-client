"""Reads the events of every calendar of the key's owner between two times. Used by `backend/routes/calendar_events.py`.

The requests run in threads, a few calendars at a time, so the event loop waits on none of them. A calendar whose events
cannot be read is left out and counted, so that one broken subscription does not hide the others, and the screen can say
that a busy time may look free. The read as a whole fails when the key cannot be used, when the list of calendars cannot
be read, or when not one calendar can. Each read leaves one log line, with counts and the kinds of failure, and nothing
an event or a calendar says.
"""
from __future__ import annotations

import asyncio
import logging
import time
import urllib.parse
from collections import Counter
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
#: How the reason of a failure of the calendar API begins; a failure of the key begins otherwise.
API_REASON_PREFIX = "api_"


class CalendarRead(NamedTuple):
    """What one read gave: the events, and how many calendars could not be read."""

    events: list[CalendarEvent]
    unread_count: int


class _Calendar(NamedTuple):
    id: str
    color: str | None


class CalendarReader:
    """The calendars of the owners of the key files it is asked with."""

    def __init__(self, tokens: AccessTokens | None = None) -> None:
        self._tokens = tokens or AccessTokens()

    async def load(self, credentials_file: Path, time_min: str, time_max: str) -> CalendarRead:
        """The events of every calendar of the key in `credentials_file` that reach into `time_min`..`time_max` (times
        with their offsets), calendar by calendar. Raises `CalendarFailure` when none can be had."""
        started = time.monotonic()
        try:
            calendars = await asyncio.to_thread(self._load_calendars, credentials_file)
            slots = asyncio.Semaphore(MAX_READS_AT_ONCE)

            async def load_one(calendar: _Calendar) -> list[CalendarEvent] | CalendarFailure:
                async with slots:
                    try:
                        return await asyncio.to_thread(self._load_events, credentials_file, calendar, time_min, time_max)
                    except CalendarFailure as failure:
                        if not failure.reason.startswith(API_REASON_PREFIX):
                            raise
                        return failure

            per_calendar = await asyncio.gather(*(load_one(calendar) for calendar in calendars))
            unread = [part for part in per_calendar if isinstance(part, CalendarFailure)]
            if unread and len(unread) == len(calendars):
                raise unread[0]
        except CalendarFailure as failure:
            logger.warning("calendar: unreachable reason=%s", failure.reason)
            raise
        except Exception as error:
            # the message of an error can hold what Google answered, so its kind alone is written
            reason = f"error_{type(error).__name__}"
            logger.warning("calendar: unreachable reason=%s", reason)
            raise CalendarFailure(reason) from None
        events = [event for part in per_calendar if not isinstance(part, CalendarFailure) for event in part]
        kinds = Counter(failure.reason for failure in unread)
        reasons = ",".join(f"{reason}:{count}" for reason, count in sorted(kinds.items()))
        logger.log(logging.WARNING if unread else logging.INFO, "calendar: calendars=%d events=%d unread=%d ms=%d%s",
                   len(calendars), len(events), len(unread), round((time.monotonic() - started) * 1000),
                   f" unread_reasons={reasons}" if unread else "")
        return CalendarRead(events, len(unread))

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
