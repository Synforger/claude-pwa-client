"""Which lines between rows are allowed: a dependency joins tasks and subtasks only, never closes a loop, and may point at
another Deck file by its name; related and duplicate may join any two rows; a milestone line joins a project to a milestone and nothing else. Pure. Used by `service/link_service.py`.
"""
from __future__ import annotations

from typing import Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.vocabulary import Level, LinkKind

DEPENDING_LEVELS = frozenset({Level.TASK, Level.SUBTASK})


def link_problems(kind: LinkKind, item: Item, other: Item | None, external_db: str | None, existing: Sequence[Link]) -> list[str]:
    """The codes of everything wrong with a line of `kind` from `item` to `other` (or to the file `external_db`).
    `existing` are the dependencies there are already."""
    if (other is None) == (external_db is None):
        return ["need_other_or_external"]
    if external_db is not None:
        return [] if kind is LinkKind.DEPENDS and item.level in DEPENDING_LEVELS else ["external_only_depends_of_task_or_subtask"]
    if other.id == item.id:
        return ["link_to_itself"]
    if kind is LinkKind.MILESTONE:
        return [] if item.level is Level.PROJECT and other.level is Level.MILESTONE else ["milestone_line_project_to_milestone"]
    if kind is not LinkKind.DEPENDS:
        return []
    if item.level not in DEPENDING_LEVELS or other.level not in DEPENDING_LEVELS:
        return ["depends_only_task_or_subtask"]
    if item.id is not None and other.id is not None and makes_loop(existing, item.id, other.id):
        return ["dependency_loop"]
    return []


def makes_loop(dependencies: Sequence[Link], item_id: int, other_id: int) -> bool:
    """Whether `item_id` needing `other_id` would close a loop: `other_id` already needs `item_id`, directly or through
    others."""
    needs: dict[int, list[int]] = {}
    for link in dependencies:
        if link.kind is LinkKind.DEPENDS and link.other_id is not None:
            needs.setdefault(link.item_id, []).append(link.other_id)
    seen: set[int] = set()
    pending = [other_id]
    while pending:
        current = pending.pop()
        if current == item_id:
            return True
        if current in seen:
            continue
        seen.add(current)
        pending.extend(needs.get(current, []))
    return False
