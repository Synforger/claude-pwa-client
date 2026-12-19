"""Fills a notebook of the test backend with one event of a calendar, for the scenario that opens the sheet of an event
(`scenarios/_golden/deck-sheet.spec.js`, through `helpers/deck-sample.js`). The event is one a calendar gave, with a place, a
multi-line description, three guests, an organizer, the address that joins its meeting, two attachments and the address of its page (as a read of Google's answer keeps them), so the sheet has
something to show.

    python load_sheet_event.py <notebook file>

The event starts at noon today on the backend's machine and lasts one hour: the grid of the week shows the hours from 7:00 to 22:00, so an event at the hour that is now would be out of it at night.
A notebook that already has this event is left as it is (the scenario declares the notebook and lets it go after).
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.calendar_entry import CalendarEntry, CalendarSyncState  # noqa: E402
from backend.deck.rules import calendar_times  # noqa: E402
from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import calendar_service  # noqa: E402
from backend.deck.store import calendar_rows  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402
from backend.google_calendar.calendar_attachment import CalendarAttachment  # noqa: E402
from backend.google_calendar.calendar_guest import CalendarGuest  # noqa: E402

EVENT_TITLE = "Dentist visit"
NOON_HOUR = 12
CALENDAR_ID = "dentist@example.com"
CALENDAR_NAME = "Family"
DESCRIPTION = "\n".join(["Bring the insurance card and the old x-rays.", "", *(f"Step {number}: a line of the plan of the visit." for number in range(1, 13))])
GUESTS = (CalendarGuest("Aki Tanaka", "aki@example.com", "accepted"), CalendarGuest("Bo Lee", "bo@example.com", "declined"),
          CalendarGuest(None, "clinic@example.com", "needsAction"))
ORGANIZER = CalendarGuest("Dr. Mori", "mori@example.com", None)
ATTACHMENTS = (CalendarAttachment("Intake form", "https://drive.google.com/file/d/form/view"), CalendarAttachment("X-ray list", "https://drive.google.com/file/d/xray/view"))


def main(argv: list[str]) -> int:
    """Add the event of the module docstring to the notebook file named in `argv`."""
    start = datetime.now(timezone.utc).astimezone().replace(hour=NOON_HOUR, minute=0, second=0, microsecond=0)
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        if not any(entry.title == EVENT_TITLE for entry in calendar_service.list_entries(database, start - timedelta(days=1), start + timedelta(days=2))):
            _keep_event(database, start)
    return 0


def _keep_event(database: DeckDatabase, start: datetime) -> None:
    """Keep the event of the docstring as a read of the calendar `CALENDAR_ID` would."""
    end = start + timedelta(hours=1)
    entry = CalendarEntry("dentist-1", CALENDAR_ID, "#9fe1e7", EVENT_TITLE, start.isoformat(), end.isoformat(), False, None, None, False,
                          "Clinic, 2nd floor", DESCRIPTION, GUESTS, "https://www.google.com/calendar/event?eid=dentist", CALENDAR_NAME, ORGANIZER,
                          "https://meet.google.com/dnt-visit-now", ATTACHMENTS)
    with database.transaction() as connection:
        calendar_rows.save_sync_state(connection, CalendarSyncState(CALENDAR_ID, "#9fe1e7", None, None, None, None, CALENDAR_NAME))
        calendar_rows.put_synced_entry(connection, entry, calendar_times.span_of(entry.starts_at, entry.ends_at, False), database.now())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
