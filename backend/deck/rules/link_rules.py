"""Which lines between rows are allowed: a dependency joins two rows of the same level (a task or a request to a task or a request, a project to a project), never closes a loop,
and may point at another Deck file by its name; related and duplicate may join any two rows; a milestone line joins a project or a milestone to a milestone (`rules/milestone_nesting.py`), not to the milestone a project already sits under by `parent_id` (`milestone_already_parent`);
a theme line joins a theme, a project or a milestone to a theme (`rules/theme_links.py`). Pure. Used by `service/link_service.py`.
"""
from __future__ import annotations

from typing import Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.milestone_nesting import nesting_problems
from backend.deck.rules.theme_links import theme_link_problems
from backend.deck.vocabulary import Level, LinkKind

DEPENDING_LEVELS = frozenset({Level.TASK, Level.SUBTASK, Level.PROJECT})
# The levels that depend on each other: a request on a task and a task on a request, a project on a project, and not across.
_DEPENDING_GROUPS = (frozenset({Level.TASK, Level.SUBTASK}), frozenset({Level.PROJECT}))


def link_problems(kind: LinkKind, item: Item, other: Item | None, external_db: str | None, existing: Sequence[Link], rows: Sequence[Item] = ()) -> list[str]:
    """The codes of everything wrong with a line of `kind` from `item` to `other` (or to the file `external_db`).
    `existing` are the lines there are already, `rows` every row of the file (read for the loops of a theme line)."""
    if (other is None) == (external_db is None):
        return ["need_other_or_external"]
    if external_db is not None:
        return [] if kind is LinkKind.DEPENDS and item.level in DEPENDING_LEVELS else ["external_only_depends_of_task_subtask_or_project"]
    if other.id == item.id:
        return ["link_to_itself"]
    if kind is LinkKind.MILESTONE:
        if item.level not in (Level.PROJECT, Level.MILESTONE) or other.level is not Level.MILESTONE:
            return ["milestone_line_project_or_milestone_to_milestone"]
        if item.parent_id == other.id:
            return ["milestone_already_parent"]
        return nesting_problems(item, other, existing) if item.level is Level.MILESTONE else []
    if kind is LinkKind.THEME:
        return theme_link_problems(item, other, rows, existing)
    if kind is not LinkKind.DEPENDS:
        return []
    if item.level not in DEPENDING_LEVELS or other.level not in DEPENDING_LEVELS:
        return ["depends_only_task_subtask_or_project"]
    if not any(item.level in group and other.level in group for group in _DEPENDING_GROUPS):
        return ["depends_same_level"]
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
