"""Fills a notebook of the test backend with one event of a calendar, for the scenario that opens the sheet of an event
(`scenarios/_golden/deck-sheet.spec.js`, through `helpers/deck-sample.js`).

    python load_sheet_event.py <notebook file>

The event starts at noon today on the backend's machine and lasts one hour: the grid of the week shows the hours from 7:00 to 22:00, so an event at the hour that is now would be out of it at night.
A notebook that already has this event is left as it is (the scenario declares the notebook and lets it go after).
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import calendar_service  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402

EVENT_TITLE = "Dentist visit"
NOON_HOUR = 12


def main(argv: list[str]) -> int:
    """Add the event of the module docstring to the notebook file named in `argv`."""
    start = datetime.now(timezone.utc).astimezone().replace(hour=NOON_HOUR, minute=0, second=0, microsecond=0)
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        if not any(entry.title == EVENT_TITLE for entry in calendar_service.list_entries(database, start - timedelta(days=1), start + timedelta(days=2))):
            calendar_service.add_deck_entry(database, title=EVENT_TITLE, starts_at=start.isoformat(), ends_at=(start + timedelta(hours=1)).isoformat())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
