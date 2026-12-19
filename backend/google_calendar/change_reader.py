"""Reads what changed in the events of a calendar since the last read, by Google's sync token. Used by
`backend/deck/service/calendar_sync_service.py`.

The first read of a calendar is a full one: the events between two times, the repeating ones as single instances. At its
last page Google gives a sync token; a later read sends that token and gets only what changed since, deleted events
included. Google refuses a request that mixes the token with `timeMin`, `timeMax` or `orderBy`, and wants every other
parameter the same as in the full read, so the two requests differ in nothing else. A token Google no longer knows (HTTP
410) is dropped and the calendar is read in full again; the answer says so (`full`), since the events kept from before are
then to be replaced and not added to. The documents: https://developers.google.com/workspace/calendar/api/v3/reference/events/list
and https://developers.google.com/workspace/calendar/api/guides/sync

The calls block, so the caller runs them in a thread. A failure is a `CalendarFailure` that names its kind only; nothing an
event or a calendar says is logged here.
"""
from __future__ import annotations

import urllib.parse
from pathlib import Path
from typing import NamedTuple

from backend.google_calendar import google_transport
from backend.google_calendar.access_tokens import AccessTokens
from backend.google_calendar.calendar_change import CalendarChange, change_of
from backend.google_calendar.calendar_failure import CalendarFailure

#: The most items Google gives in one answer, of the list of calendars and of a calendar's events.
CALENDARS_PER_PAGE = 250
EVENTS_PER_PAGE = 2500
#: A list that goes on past this many answers is taken for a broken one.
MAX_PAGES = 20
#: The HTTP status Google answers a sync token it no longer knows with.
SYNC_TOKEN_GONE_STATUS = 410
#: What is asked of each event: its times and title, its place, description, guests (name, address, answer) and the address of its page, its
#: organizer (name, address), the address that joins its video meeting and its attachments (title, address). A repeating event is read as single
#: events (`singleEvents`), so its rule (`recurrence`) is not asked for: an event is kept with the id of the series it belongs to.
EVENT_FIELDS = ("nextPageToken,nextSyncToken,items(id,status,updated,summary,start,end,recurringEventId,location,description,htmlLink,"
                "attendees(displayName,email,responseStatus),organizer(displayName,email),hangoutLink,"
                "conferenceData(entryPoints(entryPointType,uri)),attachments(title,fileUrl))")


class CalendarSource(NamedTuple):
    """One calendar of the key's owner, its color and the name its owner sees it by (None when Google gives none)."""

    id: str
    color: str | None
    name: str | None = None


class ChangeRead(NamedTuple):
    """What one read gave: the changes, the token for the next read, and whether this was a full read (the token it was
    given was refused, or it had none)."""

    changes: list[CalendarChange]
    next_sync_token: str
    full: bool


class ChangeReader:
    """The calendars of the owners of the key files it is asked with, read by change."""

    def __init__(self, tokens: AccessTokens | None = None) -> None:
        self._tokens = tokens or AccessTokens()

    def list_calendars(self, credentials_file: Path) -> list[CalendarSource]:
        """Every calendar of the key in `credentials_file`."""
        items = self._load_items(credentials_file, "/users/me/calendarList", {
            "maxResults": str(CALENDARS_PER_PAGE),
            "fields": "nextPageToken,items(id,backgroundColor,summary,summaryOverride)",
        })[0]
        return [CalendarSource(item["id"], item.get("backgroundColor"), _name_of(item))
                for item in items if isinstance(item, dict) and isinstance(item.get("id"), str)]

    def read_changes(self, credentials_file: Path, calendar_id: str, sync_token: str | None, time_min: str,
                     time_max: str) -> ChangeRead:
        """The changes of the calendar since `sync_token`; the events between `time_min` and `time_max` (times with their
        offsets) when there is no token or Google refuses it. Raises `CalendarFailure`."""
        if sync_token is not None:
            try:
                return self._read(credentials_file, calendar_id, {"syncToken": sync_token}, full=False)
            except CalendarFailure as failure:
                if failure.status != SYNC_TOKEN_GONE_STATUS:
                    raise
        return self._read(credentials_file, calendar_id, {"timeMin": time_min, "timeMax": time_max}, full=True)

    def _read(self, credentials_file: Path, calendar_id: str, selection: dict[str, str], *, full: bool) -> ChangeRead:
        path = f"/calendars/{urllib.parse.quote(calendar_id, safe='')}/events"
        items, next_sync_token = self._load_items(credentials_file, path, {
            "singleEvents": "true",
            "maxResults": str(EVENTS_PER_PAGE),
            "fields": EVENT_FIELDS,
            **selection,
        })
        if not next_sync_token:
            raise CalendarFailure("api_no_sync_token")
        return ChangeRead([change for change in map(change_of, items) if change is not None], next_sync_token, full)

    def _load_items(self, credentials_file: Path, path: str, query: dict[str, str]) -> tuple[list, str | None]:
        """Every item of a list over its pages, and the sync token of its last page (None when it gives none)."""
        items: list = []
        page: dict[str, str] = {}
        for _ in range(MAX_PAGES):
            answer = self._load_page(credentials_file, path, {**query, **page})
            items.extend(answer.get("items", []))
            if not answer.get("nextPageToken"):
                token = answer.get("nextSyncToken")
                return items, token if isinstance(token, str) else None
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


def _name_of(calendar: dict) -> str | None:
    """The name the owner gave the calendar in their own list, else the one the calendar has."""
    for key in ("summaryOverride", "summary"):
        if isinstance(calendar.get(key), str) and calendar[key]:
            return calendar[key]
    return None
