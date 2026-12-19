"""One event as a CalDAV calendar holds it for Deck (a title, a start, an end and whether it is of whole days), and when two
are the same event. Used by `caldav_ics.py`, `calendar_mirror.py` and `backend/deck/service/caldav_service.py`.
"""
from __future__ import annotations

from datetime import datetime
from typing import NamedTuple


class CalDavEvent(NamedTuple):
    """`uid` is the event's name in the calendar (the file `<uid>.ics`). `starts_at` and `ends_at` are ISO 8601: a time with its
    offset, or for an event of whole days a date where `ends_at` is the day after the last one."""

    uid: str
    title: str
    starts_at: str
    ends_at: str
    all_day: bool

    def same_as(self, other: CalDavEvent) -> bool:
        """Whether `other` says the same of the event: the same title, the same moments (an offset does not matter), the same
        kind. The name is not compared, since a calendar is asked for an event by its name."""
        if self.title != other.title or self.all_day != other.all_day:
            return False
        try:
            if self.all_day:
                return self.starts_at[:10] == other.starts_at[:10] and self.ends_at[:10] == other.ends_at[:10]
            return (datetime.fromisoformat(self.starts_at) == datetime.fromisoformat(other.starts_at)
                    and datetime.fromisoformat(self.ends_at) == datetime.fromisoformat(other.ends_at))
        except ValueError:
            return False
