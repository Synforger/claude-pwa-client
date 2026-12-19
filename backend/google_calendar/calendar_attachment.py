"""One file attached to an event of a calendar, as Google lists it. Used by `calendar_change.py` (what a read gives) and by
`backend/deck/calendar_entry.py` (what Deck keeps)."""
from __future__ import annotations

from typing import NamedTuple


class CalendarAttachment(NamedTuple):
    """An attachment: its title (the address when the calendar gives none) and the web address it is opened at."""

    title: str
    url: str
