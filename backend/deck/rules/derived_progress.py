"""What Deck says of a goal and of a project from the rows under it, never kept in the file (as a sum of estimates is not, `rules/totals.py`): a derived
state (`todo`: nothing under it has begun; `doing`: one has begun or been done; `done_ready`: nothing under it is open and at least one is done, so its owner may close it)
and the progress (how many rows under it are done, doing, waiting and to do, with the estimate and the actual added up from the leaves). A goal counts its projects
(and a task still sitting directly under it), a project its tasks; a cancelled row is not counted at all. The state the owner writes on the row is left as it is:
only the owner closes a row. Pure. Used by `service/read_service.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping, Sequence

from backend.deck.item import Item
from backend.deck.rules.rows_under import children_of
from backend.deck.rules.totals import DIGITS, Amounts, Totals, totals_of
from backend.deck.vocabulary import Level, State


class DerivedState(StrEnum):
    """Where a goal or a project stands by what is under it."""

    TODO = "todo"
    DOING = "doing"
    DONE_READY = "done_ready"


@dataclass(frozen=True, slots=True)
class Progress:
    """The rows just under a goal or a project, a cancelled one left out: `total` is `done + doing + waiting + todo`. `todo` also holds what is
    provisional or put away as `someday` (nothing of it has begun). `estimate_pct` and `actual_pct` are the head's and the children's shares of the
    7-day window added up from the leaves in and under the row (None where nothing is estimated, or done)."""

    done: int
    total: int
    doing: int
    waiting: int
    todo: int
    estimate_pct: float | None
    actual_pct: float | None


@dataclass(frozen=True, slots=True)
class Derived:
    state: DerivedState
    progress: Progress


# The levels each level counts when it is looked at from above (a task may still sit directly under a goal).
COUNTED_LEVELS: dict[Level, tuple[Level, ...]] = {Level.GOAL: (Level.PROJECT, Level.TASK), Level.PROJECT: (Level.TASK,)}
# The order they are worked out in: a goal reads what its projects came to.
_ORDER = (Level.PROJECT, Level.GOAL)


def derive_all(items: Sequence[Item]) -> dict[int, Derived]:
    """The derived state and progress of every goal and project of `items` (every row of the file), by id."""
    children = children_of(items)
    found: dict[int, Derived] = {}
    for level in _ORDER:
        for item in items:
            if item.level is level and item.id is not None:
                counted = [child for child in children.get(item.id, []) if child.level in COUNTED_LEVELS[level]]
                found[item.id] = derive(counted, found, totals_of(item.id, items))
    return found


def derive(counted: Sequence[Item], derived: Mapping[int, Derived], totals: Totals) -> Derived:
    """The state and progress from the rows just under (`counted`), the derived state of each project among them (`derived`) and the totals under the row."""
    buckets = [bucket for child in counted if (bucket := _bucket_of(child, derived)) is not None]
    done, doing, waiting, todo = (buckets.count(name) for name in _BUCKETS)
    progress = Progress(done=done, total=len(buckets), doing=doing, waiting=waiting, todo=todo,
                        estimate_pct=_pct(totals.estimate), actual_pct=_pct(totals.actual))
    return Derived(_state_of(progress), progress)


_BUCKETS = ("done", "doing", "waiting", "todo")


def _bucket_of(child: Item, derived: Mapping[int, Derived]) -> str | None:
    """Which count a row under falls in, None for a row that is not counted. A project that is not closed or waiting counts as what its own tasks came to."""
    if child.state is State.CANCELLED:
        return None
    if child.state is State.DONE:
        return "done"
    if child.state is State.WAITING:
        return "waiting"
    if child.level is Level.PROJECT:
        below = derived.get(child.id or 0)
        return "todo" if below is None or below.state is DerivedState.TODO else "doing"
    return "doing" if child.state is State.DOING else "todo"


def _state_of(progress: Progress) -> DerivedState:
    if progress.doing + progress.waiting + progress.todo == 0 and progress.done >= 1:
        return DerivedState.DONE_READY
    if progress.doing + progress.waiting + progress.done > 0:
        return DerivedState.DOING
    return DerivedState.TODO


def _pct(amounts: Amounts | None) -> float | None:
    """The head's share and the children's share of the window together, None when nothing is held."""
    return None if amounts is None else round(amounts.head_pct + amounts.children_pct, DIGITS)
