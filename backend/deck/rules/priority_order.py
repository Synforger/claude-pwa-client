"""The one order of what to do: a lexicographic key of (is it blocked, is a deadline within 3 days, the place in
the operator's hand order, the due date). A row that blocks others takes the earliest deadline of the rows it blocks. Pure:
it takes every row and every line and returns the open tasks and subtasks (not the ones put away for someday) in order. Every tab takes its own rows from the
top of the same order. Used by `service/read_service.py`.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Mapping, Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.dates import parse_date
from backend.deck.rules.hand_position import hand_position
from backend.deck.rules.thresholds import DATE_SOON_DAYS
from backend.deck.vocabulary import CLOSED_STATES, Level, LinkKind, State

_NO_DATE = date.max
RANKED_LEVELS = frozenset({Level.TASK, Level.SUBTASK})
# A row put away for someday is not work to take up.
_NOT_RANKED = CLOSED_STATES | {State.SOMEDAY}


def priority_order(items: Sequence[Item], links: Sequence[Link], today: date) -> list[Item]:
    """The open tasks and subtasks of `items` in the order to take them. `items` holds every row (the parents give the
    place), `links` every line. A row waits behind a dependency that is not done, or that points at another Deck file."""
    by_id = {item.id: item for item in items if item.id is not None}
    prerequisites = _prerequisites(links)
    blocks = _blocked_by_me(links)
    soon_limit = today + timedelta(days=DATE_SOON_DAYS)
    ranked = [item for item in items if item.level in RANKED_LEVELS and item.state not in _NOT_RANKED]

    def key(item: Item) -> tuple:
        deadline = _inherited_deadline(item, by_id, blocks)
        return (
            _is_blocked(item, by_id, prerequisites),
            not (deadline is not None and deadline <= soon_limit),
            hand_position(item, by_id),
            parse_date(item.due) or _NO_DATE,
            item.id or 0,
        )

    return sorted(ranked, key=key)


def _prerequisites(links: Sequence[Link]) -> dict[int, list[Link]]:
    found: dict[int, list[Link]] = {}
    for link in links:
        if link.kind is LinkKind.DEPENDS:
            found.setdefault(link.item_id, []).append(link)
    return found


def _blocked_by_me(links: Sequence[Link]) -> dict[int, list[int]]:
    """For each row, the rows that wait for it."""
    found: dict[int, list[int]] = {}
    for link in links:
        if link.kind is LinkKind.DEPENDS and link.other_id is not None:
            found.setdefault(link.other_id, []).append(link.item_id)
    return found


def _is_blocked(item: Item, by_id: Mapping[int, Item], prerequisites: Mapping[int, list[Link]]) -> bool:
    for link in prerequisites.get(item.id or 0, []):
        if link.other_id is None:
            return True
        other = by_id.get(link.other_id)
        if other is None or other.state is not State.DONE:
            return True
    return False


def _inherited_deadline(item: Item, by_id: Mapping[int, Item], blocks: Mapping[int, list[int]]) -> date | None:
    """The earliest deadline of the row itself and of every open row that waits for it, through any number of steps."""
    deadlines: list[date] = []
    seen: set[int] = set()
    pending = [item.id or 0]
    while pending:
        current_id = pending.pop()
        if current_id in seen:
            continue
        seen.add(current_id)
        current = by_id.get(current_id)
        if current is None or (current_id != item.id and current.state in CLOSED_STATES):
            continue
        if (deadline := parse_date(current.deadline)) is not None:
            deadlines.append(deadline)
        pending.extend(blocks.get(current_id, []))
    return min(deadlines) if deadlines else None
