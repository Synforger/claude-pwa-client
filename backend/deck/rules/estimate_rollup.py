"""The estimate of a row that has rows under it that hold an estimate is their sum: when an estimate under a row is put or
changed, each row above it takes the sum of what is under it in its three fields (`rolled_up`), and while rows under a row
hold an estimate the row's own three fields are not written by hand (`estimate_from_children`, `hand_written_problems`). Pure.
Used by `rules/edit_rules.py` and `service/estimate_rollup_service.py`.
"""
from __future__ import annotations

from typing import Mapping, Sequence

from backend.deck.item import ESTIMATE_FIELDS, Item
from backend.deck.rules.totals import DIGITS, estimate_below
from backend.deck.vocabulary import Level

ESTIMATE_FROM_CHILDREN = "estimate_from_children"


def hand_written_problems(before: Item, after: Item, children: Sequence[Item]) -> list[str]:
    """`estimate_from_children` for a write that changes an estimate field of a row while a row under it holds an estimate."""
    changed = any(getattr(before, name) != getattr(after, name) for name in ESTIMATE_FIELDS)
    holds = any(any(getattr(child, name) is not None for name in ESTIMATE_FIELDS) for child in children)
    return [ESTIMATE_FROM_CHILDREN] if changed and holds else []


def rolled_up(items: Mapping[int, Item], from_parent_id: int | None) -> list[Item]:
    """The rows from `from_parent_id` up to the top whose estimate is not yet the sum of what is under them, each as it must be written
    (nearest first; a goal and a milestone hold no estimate, so the walk ends below them). `items` is every row of the file, by id; a row that holds nothing under it with an estimate is left as it is."""
    changed: list[Item] = []
    rows = dict(items)
    parent_id = from_parent_id
    seen: set[int] = set()
    while parent_id is not None and parent_id in rows and parent_id not in seen:
        seen.add(parent_id)
        row = rows[parent_id]
        if row.level in (Level.GOAL, Level.MILESTONE):
            break
        total = estimate_below(parent_id, list(rows.values()))
        if total is not None:
            values = dict(zip(ESTIMATE_FIELDS, (round(total.head_pct, DIGITS), round(total.children_pct, DIGITS), round(total.hours, DIGITS))))
            if any(getattr(row, name) != value for name, value in values.items()):
                row = row.with_changes(**values)
                rows[parent_id] = row
                changed.append(row)
        parent_id = row.parent_id
    return changed
