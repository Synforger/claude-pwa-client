"""How often and how far the due day of each row was pushed later, counted from the record: a due day pushed is free for a tab (it
adjusts it by itself inside every deadline), so the record is what notices a row that keeps slipping. A line that sets a due day
where there was none, or takes it off, is not a push. Pure. Used by `service/read_service.py` and `rules/marks.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from backend.deck.event import Event
from backend.deck.rules.dates import parse_date
from backend.deck.rules.thresholds import DUE_SLIP_COUNT, DUE_SLIP_DAYS_MAX
from backend.deck.vocabulary import EventKind


@dataclass(frozen=True, slots=True)
class DueSlip:
    """The pushes of one row: how many, and the days they add up to."""

    count: int = 0
    days: int = 0

    @property
    def is_slipping(self) -> bool:
        return self.count >= DUE_SLIP_COUNT or self.days > DUE_SLIP_DAYS_MAX


def due_slips(events: Iterable[Event]) -> dict[int, DueSlip]:
    """The pushes of each row that has any, by row id."""
    found: dict[int, DueSlip] = {}
    for event in events:
        if event.kind is not EventKind.DATES_CHANGED or "due" not in event.payload:
            continue
        change = event.payload["due"]
        old, new = parse_date(change.get("from")), parse_date(change.get("to"))
        if old is None or new is None or new <= old:
            continue
        slip = found.get(event.item_id, DueSlip())
        found[event.item_id] = DueSlip(slip.count + 1, slip.days + (new - old).days)
    return found
