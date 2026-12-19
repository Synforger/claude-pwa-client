"""The sum of the estimates and of the actuals under a row: only the leaves are added, a leaf being the lowest
row that holds a value, so a task that has estimated subtasks counts as its subtasks and not twice. A goal holds no value
of its own. The estimate a row holds while rows under it hold one is this same sum (`estimate_below`, written by
`rules/estimate_rollup.py`), so the stored value and the total shown never differ. Pure. Used by `service/read_service.py` and
`rules/estimate_rollup.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

from backend.deck.item import ACTUAL_FIELDS, ESTIMATE_FIELDS, Item


# Amounts are in % of a window and in hours: sums are kept to this many digits.
DIGITS = 6


@dataclass(frozen=True, slots=True)
class Amounts:
    """The three numbers kept for a row: the head's share and the children's share of the 7-day window of their account (in %), and hours."""

    head_pct: float = 0.0
    children_pct: float = 0.0
    hours: float = 0.0

    def plus(self, other: Amounts) -> Amounts:
        """The sum, kept to `DIGITS` digits so that float noise makes no difference between a stored sum and a total shown."""
        return Amounts(round(self.head_pct + other.head_pct, DIGITS), round(self.children_pct + other.children_pct, DIGITS),
                       round(self.hours + other.hours, DIGITS))


@dataclass(frozen=True, slots=True)
class Totals:
    """`None` where nothing at all is estimated (or done) under the row."""

    estimate: Amounts | None
    actual: Amounts | None


def totals_of(item_id: int, items: Sequence[Item]) -> Totals:
    """The totals under (and in) the row `item_id`."""
    by_id = {item.id: item for item in items}
    children: Mapping[int, list[Item]] = _children_of(items)
    return Totals(
        estimate=_leaf_sum(by_id[item_id], children, ESTIMATE_FIELDS),
        actual=_leaf_sum(by_id[item_id], children, ACTUAL_FIELDS),
    )


def estimate_below(item_id: int, items: Sequence[Item]) -> Amounts | None:
    """The sum of the estimates of the rows under `item_id` (each row counting as what is under it), `None` when nothing under it holds one."""
    children = _children_of(items)
    parts = [part for child in children.get(item_id, []) if (part := _leaf_sum(child, children, ESTIMATE_FIELDS)) is not None]
    total: Amounts | None = None
    for part in parts:
        total = part if total is None else total.plus(part)
    return total


def _children_of(items: Sequence[Item]) -> dict[int, list[Item]]:
    found: dict[int, list[Item]] = {}
    for item in items:
        if item.parent_id is not None:
            found.setdefault(item.parent_id, []).append(item)
    return found


def _leaf_sum(item: Item, children: Mapping[int, list[Item]], names: tuple[str, str, str]) -> Amounts | None:
    below = [part for child in children.get(item.id or 0, []) if (part := _leaf_sum(child, children, names)) is not None]
    if below:
        total = Amounts()
        for part in below:
            total = total.plus(part)
        return total
    values = [getattr(item, name) for name in names]
    if all(value is None for value in values):
        return None
    return Amounts(*(value or 0.0 for value in values))
