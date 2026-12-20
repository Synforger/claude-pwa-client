"""The one order of what to do: a lexicographic key of (is it blocked, is a deadline within 3 days, the place in
the operator's hand order, the due date). A row that blocks others takes the earliest deadline of the rows it blocks. Pure:
it takes every row and every line and returns the open tasks and subtasks (not the ones put away for someday, and not the provisional ones: they wait for the operator's confirmation, so nobody takes them up) in order. Every tab takes its own rows from the
top of the same order. `order_heads` gives the first two parts of the key, so that a screen that puts several books together
judges "blocked" and "a deadline within 3 days" as this order does. Used by `service/read_service.py` and `doors/your_turn.py`.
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
# A row put away for someday is not work to take up, and neither is a provisional one (it waits to be confirmed).
_NOT_RANKED = CLOSED_STATES | {State.SOMEDAY, State.PROVISIONAL}


def priority_order(items: Sequence[Item], links: Sequence[Link], today: date) -> list[Item]:
    """The open tasks and subtasks of `items` in the order to take them. `items` holds every row (the parents give the
    place), `links` every line. A row waits behind a dependency that is not done, or that points at another Deck file."""
    by_id = {item.id: item for item in items if item.id is not None}
    heads = order_heads(items, links, today)
    ranked = [item for item in items if item.id in heads]

    def key(item: Item) -> tuple:
        return (*heads[item.id or 0], hand_position(item, by_id), parse_date(item.due) or _NO_DATE, item.id or 0)

    return sorted(ranked, key=key)


def order_heads(items: Sequence[Item], links: Sequence[Link], today: date) -> dict[int, tuple[int, int]]:
    """For each open task and subtask of `items` (the rows `priority_order` returns), the first two parts of its key:
    `(1 when it is blocked, 1 when no deadline within 3 days is on it or on a row it blocks)`; `0` otherwise."""
    by_id = {item.id: item for item in items if item.id is not None}
    prerequisites = _prerequisites(links)
    blocks = _blocked_by_me(links)
    soon_limit = today + timedelta(days=DATE_SOON_DAYS)
    heads: dict[int, tuple[int, int]] = {}
    for item in items:
        if item.id is None or item.level not in RANKED_LEVELS or item.state in _NOT_RANKED:
            continue
        deadline = _inherited_deadline(item, by_id, blocks)
        heads[item.id] = (int(_is_blocked(item, by_id, prerequisites)), int(not (deadline is not None and deadline <= soon_limit)))
    return heads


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
