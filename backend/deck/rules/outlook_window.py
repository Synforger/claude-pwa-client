"""What is planned and what has been spent in the 7-day window of each account: the leaves of the rows (the lowest rows that
hold an estimate or an actual) are counted in the window their due day falls in (the leaf's own due, else that of the nearest
row above it that has one), for the account of the tab that holds them: the head's % and the hours to the `head`
account of the holder's tier, the children's % to its `child` account (a % is a share of that account's 7-day window). A window is a half-open run of days
`[start, end)`. A cancelled row, and what lies under it, is left out. Pure. Used by `doors/outlook.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Callable, Mapping, Sequence

from backend.deck.item import ACTUAL_FIELDS, ESTIMATE_FIELDS, Item
from backend.deck.rules.dates import parse_date
from backend.deck.rules.totals import Amounts
from backend.deck.vocabulary import OPERATOR, State

# The accounts a tier's tabs and their children run on: (head account, child account), None where the table names none.
AccountsOfTier = Callable[[str], tuple[str | None, str | None]]
_ALL_VALUES = ESTIMATE_FIELDS + ACTUAL_FIELDS


@dataclass(frozen=True, slots=True)
class Window:
    """The days of an account's 7-day window: `start` is the first day, `end` the day it resets (not in the window)."""

    start: date
    end: date

    def holds(self, day: date) -> bool:
        return self.start <= day < self.end


@dataclass(frozen=True, slots=True)
class AccountFigures:
    """What the leaves due in an account's window add up to: all that was planned, what of it is not done yet, what has been
    spent, and how many leaves count."""

    planned: Amounts = Amounts()
    planned_open: Amounts = Amounts()
    actual: Amounts = Amounts()
    rows: int = 0

    def plus(self, other: AccountFigures) -> AccountFigures:
        return AccountFigures(self.planned.plus(other.planned), self.planned_open.plus(other.planned_open),
                              self.actual.plus(other.actual), self.rows + other.rows)


def figures_by_account(items: Sequence[Item], windows: Mapping[str, Window], accounts_of: AccountsOfTier) -> dict[str, AccountFigures]:
    """The figures of each account that has a window, over the rows of one book."""
    by_id = {item.id: item for item in items}
    children: dict[int | None, list[Item]] = {}
    for item in items:
        children.setdefault(item.parent_id, []).append(item)
    found: dict[str, AccountFigures] = {account: AccountFigures() for account in windows}
    for leaf in _leaves(None, children):
        day = parse_date(_inherited(leaf, by_id, "due"))
        tier = holder_of(leaf, by_id)
        if day is None or tier is None:
            continue
        head_account, child_account = accounts_of(tier)
        for account, part in _split(leaf, head_account, child_account):
            if account in windows and windows[account].holds(day):
                found[account] = found[account].plus(part)
    return found


def _split(leaf: Item, head_account: str | None, child_account: str | None) -> list[tuple[str, AccountFigures]]:
    """The part of the leaf each of its accounts takes: the head's % and the hours go to the head account, the children's
    % to the child account."""
    estimate = Amounts(leaf.estimate_head_pct or 0.0, leaf.estimate_children_pct or 0.0, leaf.estimate_hours or 0.0)
    actual = Amounts(leaf.actual_head_pct or 0.0, leaf.actual_children_pct or 0.0, leaf.actual_hours or 0.0)
    done = leaf.state is State.DONE
    head = Amounts(estimate.head_pct, 0.0, estimate.hours), Amounts(actual.head_pct, 0.0, actual.hours)
    child = Amounts(0.0, estimate.children_pct, 0.0), Amounts(0.0, actual.children_pct, 0.0)
    parts = []
    for account, (planned, spent) in ((head_account, head), (child_account, child)):
        if account is not None:
            parts.append((account, AccountFigures(planned, Amounts() if done else planned, spent, 1)))
    if head_account is not None and head_account == child_account:
        merged = parts[0][1].plus(parts[1][1])
        return [(head_account, AccountFigures(merged.planned, merged.planned_open, merged.actual, 1))]
    return parts


def _leaves(parent_id: int | None, children: Mapping[int | None, list[Item]]) -> list[Item]:
    """The leaves under `parent_id`: of each row, the leaves below it, else the row itself when it holds a value."""
    found: list[Item] = []
    for item in children.get(parent_id, []):
        if item.state is State.CANCELLED:
            continue
        below = _leaves(item.id, children)
        if below:
            found.extend(below)
        elif any(getattr(item, name) is not None for name in _ALL_VALUES):
            found.append(item)
    return found


def _inherited(item: Item, by_id: Mapping[int | None, Item], name: str) -> str | None:
    """The value of `name` on the row, else on the nearest row above it that has one."""
    current: Item | None = item
    while current is not None:
        value = getattr(current, name)
        if value:
            return value
        current = by_id.get(current.parent_id) if current.parent_id is not None else None
    return None


def holder_of(item: Item, by_id: Mapping[int | None, Item]) -> str | None:
    """The tier that holds the leaf: its assignee, else the assignee, else the owner, of the nearest row above. A leaf the
    operator holds is the operator's time, spent from no account."""
    current: Item | None = item
    while current is not None:
        if current.assignee == OPERATOR:
            return None
        for value in (current.assignee, current.owner):
            if value:
                return value
        current = by_id.get(current.parent_id) if current.parent_id is not None else None
    return None
