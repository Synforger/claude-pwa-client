"""The health Deck advises for a goal or a project: "at risk" when a task under it is past its due and not closed.
The owner sets the health; this only gives the advice. Pure. Used by `service/read_service.py`.
"""
from __future__ import annotations

from datetime import date
from typing import Sequence

from backend.deck.item import Item
from backend.deck.rules.dates import parse_date
from backend.deck.vocabulary import CLOSED_STATES, Health, Level


def advised_health(item: Item, items: Sequence[Item], today: date) -> Health | None:
    """`AT_RISK` for a goal or a project with an open task past its due under it, else None (nothing to advise)."""
    if item.level not in (Level.GOAL, Level.PROJECT):
        return None
    children: dict[int, list[Item]] = {}
    for row in items:
        if row.parent_id is not None:
            children.setdefault(row.parent_id, []).append(row)
    pending = list(children.get(item.id or 0, []))
    while pending:
        row = pending.pop()
        if row.level is Level.TASK and row.state not in CLOSED_STATES and (due := parse_date(row.due)) is not None and due < today:
            return Health.AT_RISK
        pending.extend(children.get(row.id or 0, []))
    return None
