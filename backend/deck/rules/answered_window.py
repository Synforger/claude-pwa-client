"""How long an answered row of your turn stays in its group: for `ANSWERED_KEEP_DAYS` after it was answered, counted the way a fork
of Deck is kept (the time of the last line of the record that moved the row to done, else when the row last changed), so that a row
shown as answered always has the conversation of its fork to go to. A row whose answering time cannot be read stays. Pure over the row
and its record. Used by `doors/your_turn.py`.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional, Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.dates import parse_time
from backend.deck.vocabulary import CLOSED_STATES, EventKind

# How long an answered row stays: the days a fork is kept after its row is closed.
ANSWERED_KEEP_DAYS = 7


def answered_at(item: Item, events: Sequence[Event]) -> Optional[datetime]:
    """When the row was last moved to its closed state (the time of its record's line, else when the row last changed); None for
    a row that is not closed or whose time cannot be read."""
    if item.state not in CLOSED_STATES:
        return None
    moves = [parse_time(event.at) for event in events
             if event.kind is EventKind.STATE_CHANGED and event.payload.get("to") == item.state.value]
    stamps = [stamp for stamp in moves if stamp is not None]
    return max(stamps) if stamps else parse_time(item.updated_at)


def is_shown(item: Item, events: Sequence[Event], now: datetime) -> bool:
    """Whether the answered row `item` is still in its group at `now`: it was answered less than `ANSWERED_KEEP_DAYS` ago."""
    answered = answered_at(item, events)
    return answered is None or now - answered < timedelta(days=ANSWERED_KEEP_DAYS)
