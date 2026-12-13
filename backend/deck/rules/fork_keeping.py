"""How long a fork of Deck is kept after its row is over: a fork stays (asleep) for `FORK_KEEP_DAYS` after the row was done or cancelled,
so that the row's answer can still be reached from its conversation (the same seven days the "answered" rows of your turn and the
done column of the kanban stay on screen), and goes when that is over or when the row is gone from its book. Pure over the row and its
record. Used by `doors/fork_patrol.py`.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional, Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.dates import parse_time
from backend.deck.vocabulary import CLOSED_STATES, EventKind

# How long a fork stays after its row was closed.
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


def fork_is_over(item: Optional[Item], events: Sequence[Event], now: datetime) -> bool:
    """Whether the fork of `item` is to be closed: the row is gone (`item` is None), or it was closed `FORK_KEEP_DAYS` ago or more.
    A row whose closing time cannot be read is kept."""
    if item is None:
        return True
    closed = closed_at(item, events)
    return closed is not None and now - closed >= timedelta(days=FORK_KEEP_DAYS)
