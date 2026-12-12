"""Which entries of a calendar fall in a range of time, and the range a request may ask for. Pure. Used by
`store/calendar_rows.py`, `service/calendar_service.py` and `calendar_door.py`.

An entry is kept with two whole numbers (`span`), the seconds of its start and end, so that the store can narrow a read with
an index whatever offsets the entries were written with. An entry of whole days has dates and no offset: its span is from the
midnight of its first day to the midnight of its end, in UTC, which can be a day off from where the reader is, so the store
reads one day wider (`SPAN_MARGIN_SEC`) and `overlaps` judges the exact range by dates.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from backend.deck.rules.dates import parse_date, parse_time

#: The widest range one request may ask for (the screen asks for two weeks).
MAX_RANGE = timedelta(days=62)
SPAN_MARGIN_SEC = 24 * 60 * 60


def parse_range(time_from: str, time_to: str) -> tuple[datetime, datetime] | None:
    """The two times of a request; None when one is no ISO 8601 time with an offset, or the range is empty or longer than
    `MAX_RANGE`."""
    try:
        start, end = datetime.fromisoformat(time_from), datetime.fromisoformat(time_to)
    except ValueError:
        return None
    if start.tzinfo is None or end.tzinfo is None or not timedelta(0) < end - start <= MAX_RANGE:
        return None
    return start, end


def span_of(starts_at: str, ends_at: str, all_day: bool) -> tuple[int, int] | None:
    """The seconds of the start and of the end of an entry; None when either does not read."""
    start, end = (_day_start(starts_at), _day_start(ends_at)) if all_day else (parse_time(starts_at), parse_time(ends_at))
    if start is None or end is None:
        return None
    return int(start.timestamp()), int(end.timestamp())


def overlaps(starts_at: str, ends_at: str, all_day: bool, window_start: datetime, window_end: datetime) -> bool:
    """Whether an entry reaches into the window. An entry of whole days counts by the dates the window touches, in the
    offsets the window is given in; any other by the moments."""
    if all_day:
        first, after_last = parse_date(starts_at), parse_date(ends_at)
        if first is None or after_last is None:
            return False
        return first < _day_after_window(window_end) and after_last > window_start.date()
    start, end = parse_time(starts_at), parse_time(ends_at)
    return start is not None and end is not None and start < window_end and end > window_start


def _day_start(text: str) -> datetime | None:
    day = parse_date(text)
    return None if day is None else datetime(day.year, day.month, day.day, tzinfo=timezone.utc)


def _day_after_window(window_end: datetime) -> date:
    """The first day the window does not touch: the day of its end, or the next when the end is past its midnight."""
    touched = window_end.date()
    return touched if window_end.timetz().replace(tzinfo=None) == datetime.min.time() else touched + timedelta(days=1)
