"""What the screen is told of one event, taken from an item of Google's answer. Used by `calendar_reader.py`."""
from __future__ import annotations

from typing import NamedTuple


class CalendarEvent(NamedTuple):
    """One event. `start` and `end` are as Google gives them: a time with its offset, or for an event of whole days a
    date, where `end` is the day after the last one."""

    id: str
    color: str | None
    title: str
    start: str
    end: str
    all_day: bool


def event_of(item: object, color: str | None) -> CalendarEvent | None:
    """The event in `item`, in the color of its calendar; None for an item without an id, a start or an end."""
    if not isinstance(item, dict):
        return None
    start, end = item.get("start"), item.get("end")
    if not isinstance(start, dict) or not isinstance(end, dict):
        return None
    all_day = "date" in start
    field = "date" if all_day else "dateTime"
    event_id, starts_at, ends_at = item.get("id"), start.get(field), end.get(field)
    if not all(isinstance(value, str) and value for value in (event_id, starts_at, ends_at)):
        return None
    title = item.get("summary")
    return CalendarEvent(event_id, color, title if isinstance(title, str) else "", starts_at, ends_at, all_day)
