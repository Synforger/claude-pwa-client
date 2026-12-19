"""One guest of an event of a calendar, as Google lists it. Used by `calendar_change.py` (what a read gives) and by
`backend/deck/calendar_entry.py` (what Deck keeps)."""
from __future__ import annotations

from typing import NamedTuple


class CalendarGuest(NamedTuple):
    """A guest: the name the calendar shows for them and their address (either may be missing, never both), and their answer
    to the invitation as Google words it (`accepted`, `declined`, `tentative`, `needsAction`; None when it gives none)."""

    name: str | None
    email: str | None
    response: str | None
