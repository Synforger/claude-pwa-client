"""Whether an answered row of your turn is still in its group: it stays for as long as the fork of Deck that holds its conversation is
kept (`rules/fork_keeping.py`: `FORK_KEEP_DAYS` after the row was closed, counted from the same line of its record), so that a row shown as
answered always has the conversation to go to. Pure over the row and its record. Used by `doors/your_turn.py`.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.fork_keeping import FORK_KEEP_DAYS, closed_at


def is_shown(item: Item, events: Sequence[Event], now: datetime) -> bool:
    """Whether the answered row `item` is still in its group at `now`: it was closed less than `FORK_KEEP_DAYS` ago. A row whose closing
    time cannot be read stays, as its fork does."""
    closed = closed_at(item, events)
    return closed is None or now - closed < timedelta(days=FORK_KEEP_DAYS)
