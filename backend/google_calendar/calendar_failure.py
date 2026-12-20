"""The failure of a read of the calendar. Raised by the modules of `backend/google_calendar/`."""
from __future__ import annotations


class CalendarFailure(Exception):
    """The calendar could not be read. `reason` is the kind of failure, the only thing about it that is logged;
    `status` is the HTTP status Google refused with, when it did."""

    def __init__(self, reason: str, status: int | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.status = status
