"""Where a row stands in the operator's hand order: the position of its goal among the goals, then of its
project in the goal, then of its task in the project (then of its subtask in the task). The daily-errands goal comes last
among the goals. Pure. Used by `rules/priority_order.py`.
"""
from __future__ import annotations

from typing import Mapping

from backend.deck.item import Item
from backend.deck.rules.permanent_names import DAILY_GOAL_KEY
from backend.deck.vocabulary import Level


def ancestors(item: Item, items_by_id: Mapping[int, Item]) -> list[Item]:
    """The parents of `item`, nearest first. A parent missing from `items_by_id` ends the walk."""
    found: list[Item] = []
    seen = {item.id}
    current = item
    while current.parent_id is not None and current.parent_id not in seen:
        parent = items_by_id.get(current.parent_id)
        if parent is None:
            break
        found.append(parent)
        seen.add(parent.id)
        current = parent
    return found


def hand_position(item: Item, items_by_id: Mapping[int, Item]) -> tuple[tuple[int, int], ...]:
    """The place of `item` as a tuple that sorts in the hand order: one `(last?, position)` for each row from its goal
    down to itself. A row sorts before its own children (a shorter tuple sorts first)."""
    chain = [*reversed(ancestors(item, items_by_id)), item]
    return tuple((int(row.level is Level.GOAL and row.permanent_key == DAILY_GOAL_KEY), row.position) for row in chain)
