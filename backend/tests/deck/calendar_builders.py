"""What the tests of the calendar of Deck share: a source of changes that stands in for Google (it answers what the test queued
and notes what it was asked), the changes it answers with, and a clock a test moves by hand. Used by the tests of
`backend/deck/` that read calendars. Every word a test must never find in a log holds `MARK`.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple

from backend.google_calendar.calendar_change import CalendarChange
from backend.google_calendar.calendar_attachment import CalendarAttachment
from backend.google_calendar.calendar_guest import CalendarGuest
from backend.google_calendar.calendar_failure import CalendarFailure
from backend.google_calendar.change_reader import CalendarSource, ChangeRead

MARK = "zzprivate"
KEY_FILE = Path("/keys/calendar.json")
WORK = CalendarSource("work@example.com", "#9fe1e7", "Work")
HOME = CalendarSource("home@example.com", None)
MONDAY_MORNING = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)


class MovingClock:
    """A clock that stands where a test puts it."""

    def __init__(self, start: datetime = MONDAY_MORNING) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def pass_time(self, span: timedelta) -> None:
        self.now += span


class Asked(NamedTuple):
    calendar_id: str
    sync_token: str | None
    time_min: str
    time_max: str


class StandInSource:
    """Answers `read_changes` with what was queued for the calendar, in order; a queued failure is raised."""

    def __init__(self, calendars: list[CalendarSource], answers: dict[str, list[ChangeRead | CalendarFailure | Exception]]) -> None:
        self.calendars = calendars
        self.answers = answers
        self.asked: list[Asked] = []

    def list_calendars(self, credentials_file: Path) -> list[CalendarSource]:
        return self.calendars

    def read_changes(self, credentials_file: Path, calendar_id: str, sync_token: str | None, time_min: str,
                     time_max: str) -> ChangeRead:
        self.asked.append(Asked(calendar_id, sync_token, time_min, time_max))
        answer = self.answers[calendar_id].pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def timed(event_id: str, title: str, day: str = "2026-12-15", recurring: str | None = None) -> CalendarChange:
    return CalendarChange(event_id, False, f"{day}T00:00:00.000Z", f"{MARK} {title}", f"{day}T10:00:00+09:00",
                          f"{day}T11:00:00+09:00", False, recurring)


def with_body(change: CalendarChange) -> CalendarChange:
    """`change` with a place, a description, two guests, the address of its page, an organizer, a meeting address and an attachment (each word holds `MARK`)."""
    return change._replace(location=f"{MARK} room 4", description=f"{MARK} agenda\nsecond line",
                           guests=(CalendarGuest(f"{MARK} Aki", "aki@example.com", "accepted"), CalendarGuest(None, "bo@example.com", None)),
                           html_link="https://www.google.com/calendar/event?eid=abc", organizer=CalendarGuest(f"{MARK} Cy", "cy@example.com", None),
                           meeting_url="https://meet.google.com/abc-defg-hij",
                           attachments=(CalendarAttachment(f"{MARK} slides", "https://drive.google.com/file/d/1/view"),))


def whole_day(event_id: str, title: str, day: str, day_after: str) -> CalendarChange:
    return CalendarChange(event_id, False, None, f"{MARK} {title}", day, day_after, True, None)


def gone(event_id: str) -> CalendarChange:
    return CalendarChange(event_id, True, None, "", "", "", False, None)


def read(*changes: CalendarChange, token: str = "token-1", full: bool = False) -> ChangeRead:
    return ChangeRead(list(changes), token, full)
