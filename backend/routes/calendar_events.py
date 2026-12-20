"""The endpoint that answers the events of the operator's calendars, for the calendar beside the ticket list.

Which calendars depends on the tab the screen has open: the key of the nearest tier of the tab that `calendar.tiers`
names, else the default one. The reading is `backend/google_calendar/`. The answer is shown and not kept: it is marked
`no-store`, and the access log holds the tab's id and the two times of the query only.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Query, Request, Response

from backend import api_tabs
from backend._common.config import calendar_keys
from backend._common.errors import raise_error
from backend._common.local_door import LOCAL_ONLY_MESSAGE, from_this_machine_or_its_screen
from backend._common.state import sessions_meta
from backend.accounts.tier_account_settings import row_of_tier
from backend.google_calendar.calendar_failure import CalendarFailure
from backend.google_calendar.calendar_reader import CalendarReader
from backend.terminal.tab_tier import tab_tier

#: The widest range one request may ask for (the screen asks for two weeks).
MAX_RANGE = timedelta(days=62)

router = APIRouter()
reader = CalendarReader()


@router.get("/calendar/events")
async def get_calendar_events(request: Request, response: Response, session: str = Query(...),
                              time_from: str = Query(..., alias="from"),
                              time_to: str = Query(..., alias="to")) -> dict:
    """The events between two times of every calendar the tab's tier has, and how many of the calendars could not be
    read. → `{"events": [{"id", "color", "title", "start", "end", "all_day"}], "unread_calendars": 0}`

    query:
        session (str): the id of the tab the screen has open
        from (str): an ISO 8601 time with its offset
        to (str): a later one, 62 days after `from` at most
    """
    if not from_this_machine_or_its_screen(request):
        raise_error(403, "calendar_local_only", LOCAL_ONLY_MESSAGE)
    if session not in sessions_meta and not api_tabs.is_api_tab(session):
        raise_error(404, "session_not_found", f"タブが見つかりません: {session}", session=session)
    credentials_file = _key_file_of(session)
    if credentials_file is None:
        raise_error(404, "calendar_not_configured", "この段の暦はまだ繋がっていません")
    start, end = _time_of(time_from), _time_of(time_to)
    if start is None or end is None or not timedelta(0) < end - start <= MAX_RANGE:
        raise_error(400, "calendar_bad_range", "予定を読む期間が正しくありません")
    try:
        read = await reader.load(credentials_file, start.isoformat(), end.isoformat())
    except CalendarFailure:
        raise_error(502, "calendar_unreachable", "予定を読めません")
    response.headers["Cache-Control"] = "no-store"
    return {"events": [event._asdict() for event in read.events], "unread_calendars": read.unread_count}


def _key_file_of(session: str) -> Path | None:
    """The key file of the calendar of the tab `session`; None when neither its tiers nor `default` name one."""
    keys = calendar_keys()
    return row_of_tier(keys.by_tier, tab_tier(session)) or keys.default


def _time_of(text: str) -> datetime | None:
    """The time in `text`; None when it is no ISO 8601 time or says no offset."""
    try:
        time = datetime.fromisoformat(text)
    except ValueError:
        return None
    return time if time.tzinfo is not None else None
