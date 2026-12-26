"""Who made a request for the operator, which of them the machine looks at, and which are owed the question "is it still needed" the day after their due. Pure: it takes
rows and the record and answers. A request is a subtask whose assignee is the operator. The mark that the question was put is a line of the record of the row (`EventKind.NOTED`
with the key `recheck` holding the due day it was put for), so a request is asked once for a due day and not again every look. Used by `service/check_service.py`,
`doors/your_turn.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.dates import is_valid_date
from backend.deck.rules.required_fields import is_blank
from backend.deck.vocabulary import OPERATOR, EventKind, Level, State, WriterKind

# The key of the line of the record that says the question was put, and the states in which a request is open to the operator.
RECHECK_KEY = "recheck"
OPEN_STATES = frozenset({State.TODO, State.DOING, State.WAITING, State.REVIEW})


@dataclass(frozen=True, slots=True)
class Creator:
    """Who made a request: the tab (`tab`, its id) and the tier it worked in (`tier`); either may be empty when the record does not say."""

    tab: str = ""
    tier: str = ""


def is_open_request(item: Item) -> bool:
    """Whether the row is a request made for the operator that is open to them now (not provisional, not closed, not put away)."""
    return item.level is Level.SUBTASK and item.assignee == OPERATOR and item.state in OPEN_STATES


def giving_line_of(events: Sequence[Event]) -> Event | None:
    """The line that made the row or last gave it to someone: who wrote it is who asked. None when the record holds neither."""
    return next((event for event in reversed(events) if event.kind in (EventKind.CREATED, EventKind.ASSIGNEE_CHANGED)), None)


def creator_of(item: Item, events: Sequence[Event]) -> Creator | None:
    """The tab that made the request or last gave it to the operator, with its tier (the tier that wrote the line, else the owner of the row); the tab that holds the question (`counterpart_tab`) is the tab. `None` when the operator
    made it themselves (nobody to ask) or the record says nothing of who."""
    event = giving_line_of(events)
    if event is None or event.writer_kind is WriterKind.HUMAN:
        return None
    tier = str(event.payload.get("by_tier") or item.owner or "")
    tab = item.counterpart_tab if not is_blank(item.counterpart_tab) else event.writer_id
    return Creator(tab or "", tier)


def recheck_day(item: Item) -> str | None:
    """The day the request is due, the one the question is put the day after: `question_due`, else `due` (a text day, `None` when it has none or is not a date)."""
    day = item.question_due or item.due
    return day if day and is_valid_date(day) else None


def recheck_is_owed(item: Item, events: Sequence[Event], today: date) -> bool:
    """Whether the request is open past its due day and the question for that day was not put yet."""
    day = recheck_day(item)
    return is_open_request(item) and day is not None and today > date.fromisoformat(day) and not _was_put_for(day, events)


def recheck_is_open(item: Item, events: Sequence[Event]) -> bool:
    """Whether the maker of the request is checking it now: the question was put for the due day it still has, and it is still open to the operator."""
    day = recheck_day(item)
    return is_open_request(item) and day is not None and _was_put_for(day, events)


def _was_put_for(day: str, events: Sequence[Event]) -> bool:
    return any(event.kind is EventKind.NOTED and event.payload.get(RECHECK_KEY) == day for event in events)
