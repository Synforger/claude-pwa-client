"""What Deck says of a goal or a project from the rows under it: the tasks that are late (open and past their due), by name, and
from them the health it advises ("at risk" when there is one). The owner sets the health; this only gives the advice. Pure.
Used by `service/read_service.py`.
"""
from __future__ import annotations

from datetime import date
from typing import Sequence

from backend.deck.item import Item
from backend.deck.rules.dates import parse_date
from backend.deck.vocabulary import CLOSED_STATES, Health, Level


def late_tasks(item: Item, items: Sequence[Item], today: date) -> list[Item]:
    """The tasks under a goal or a project that are open and past their due, in the order of their ids. A row of another level
    has none: a task's own hold-ups are what holds it back, not the late rows under it."""
    if item.level not in (Level.GOAL, Level.PROJECT):
        return []
    children: dict[int, list[Item]] = {}
    for row in items:
        if row.parent_id is not None:
            children.setdefault(row.parent_id, []).append(row)
    late: list[Item] = []
    pending = list(children.get(item.id or 0, []))
    while pending:
        row = pending.pop()
        if row.level is Level.TASK and row.state not in CLOSED_STATES and (due := parse_date(row.due)) is not None and due < today:
            late.append(row)
        pending.extend(children.get(row.id or 0, []))
    return sorted(late, key=lambda row: row.id or 0)


def advised_health(item: Item, items: Sequence[Item], today: date) -> Health | None:
    """`AT_RISK` for a goal or a project with an open task past its due under it, else None (nothing to advise)."""
    return Health.AT_RISK if late_tasks(item, items, today) else None
