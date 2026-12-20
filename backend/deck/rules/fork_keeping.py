"""How long a closed row stays on screen: `FORK_KEEP_DAYS` after the row was done or cancelled (the same seven days the "answered" rows of your turn
and the done column of the kanban stay), counted from `closed_at`. Pure over the row and its record. Used by `rules/answered_window.py` and `rules/question_rules.py`.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.dates import parse_time
from backend.deck.vocabulary import CLOSED_STATES, EventKind

# How long a row stays on screen after it was closed.
FORK_KEEP_DAYS = 7


def closed_at(item: Item, events: Sequence[Event]) -> Optional[datetime]:
    """When the row was last moved to done or cancelled (the time of its record's line, else when the row last changed); None
    for a row that is open."""
    if item.state not in CLOSED_STATES:
        return None
    moves = [parse_time(event.at) for event in events
             if event.kind is EventKind.STATE_CHANGED and event.payload.get("to") == item.state.value]
    stamps = [stamp for stamp in moves if stamp is not None]
    return max(stamps) if stamps else parse_time(item.updated_at)

