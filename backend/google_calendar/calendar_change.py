"""One change of a calendar's events, taken from an item of Google's answer to a list request. Used by `change_reader.py`."""
from __future__ import annotations

from typing import NamedTuple

#: The `status` Google gives an event that was deleted (or one instance of a repeating event that was cancelled).
CANCELLED_STATUS = "cancelled"


class CalendarChange(NamedTuple):
    """An event as it stands now, or the news that it is gone (`deleted`; then only `id` is held, since Google may give
    nothing else of a deleted event). `start` and `end` are as Google gives them: a time with its offset, or for an event of
    whole days a date, where `end` is the day after the last one."""

    id: str
    deleted: bool
    updated: str | None
    title: str
    start: str
    end: str
    all_day: bool
    recurring_event_id: str | None


def change_of(item: object) -> CalendarChange | None:
    """The change in `item`; None for an item with no id, or a live event with no start or end."""
    if not isinstance(item, dict):
        return None
    event_id = item.get("id")
    if not isinstance(event_id, str) or not event_id:
        return None
    if item.get("status") == CANCELLED_STATUS:
        return CalendarChange(event_id, True, None, "", "", "", False, None)
    start, end = item.get("start"), item.get("end")
    if not isinstance(start, dict) or not isinstance(end, dict):
        return None
    all_day = "date" in start
    field = "date" if all_day else "dateTime"
    starts_at, ends_at = start.get(field), end.get(field)
    if not all(isinstance(value, str) and value for value in (starts_at, ends_at)):
        return None
    return CalendarChange(event_id, False, _text_or_none(item.get("updated")), _text_or_none(item.get("summary")) or "",
                          starts_at, ends_at, all_day, _text_or_none(item.get("recurringEventId")))


def _text_or_none(value: object) -> str | None:
    return value if isinstance(value, str) and value else None
