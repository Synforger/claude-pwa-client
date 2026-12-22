"""How far a milestone has come, said in two counts: the projects tied to it done of all, and the tasks put directly under it done of all (`rules/milestone_members.py`). Worked out
from the rows and never kept. A cancelled row is not counted, as in a project's progress (`rules/derived_progress.py`); a provisional or `someday` row counts as not done. Pure. Used by
`doors/progress_view.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.milestone_members import direct_tasks_of, projects_of
from backend.deck.vocabulary import Level, State


@dataclass(frozen=True, slots=True)
class Count:
    """`done` of `total` rows of one kind (a cancelled row is in neither)."""

    done: int
    total: int


@dataclass(frozen=True, slots=True)
class MilestoneProgress:
    """The projects and the direct tasks of a milestone, each counted `done` of `total`."""

    projects: Count
    tasks: Count


def milestone_progress_all(items: Sequence[Item], links: Sequence[Link]) -> dict[int, MilestoneProgress]:
    """The progress of every milestone of `items` (every row of the file), by id."""
    return {item.id: milestone_progress_of(item, items, links) for item in items if item.level is Level.MILESTONE and item.id is not None}


def milestone_progress_of(milestone: Item, items: Sequence[Item], links: Sequence[Link]) -> MilestoneProgress:
    """The progress of `milestone`."""
    return MilestoneProgress(projects=_count(projects_of(milestone, items, links)), tasks=_count(direct_tasks_of(milestone, items, links)))


def _count(rows: Sequence[Item]) -> Count:
    counted = [row for row in rows if row.state is not State.CANCELLED]
    return Count(done=sum(1 for row in counted if row.state is State.DONE), total=len(counted))
