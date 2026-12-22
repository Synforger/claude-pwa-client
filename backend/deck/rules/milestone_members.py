"""What a milestone is made of, for its progress and for the question Deck puts on it: the projects tied to it (and to the milestones under it) and the tasks put directly under it
by `parent_id` (and under the milestones under it). A task inside a project is not a member: the project counts it, and a task is never tied to a milestone by a line, so no task is
counted twice. Pure. Used by `rules/milestone_progress.py` and `rules/milestone_question.py`.
"""
from __future__ import annotations

from typing import Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.rows_under import rows_under
from backend.deck.vocabulary import Level


def projects_of(milestone: Item, items: Sequence[Item], links: Sequence[Link]) -> list[Item]:
    """The projects tied to the milestone and to the milestones under it."""
    return [row for row in rows_under(milestone, items, links) if row.level is Level.PROJECT]


def direct_tasks_of(milestone: Item, items: Sequence[Item], links: Sequence[Link]) -> list[Item]:
    """The tasks whose parent is the milestone or a milestone under it."""
    under = rows_under(milestone, items, links)
    milestone_ids = {milestone.id, *(row.id for row in under if row.level is Level.MILESTONE)}
    return [row for row in under if row.level is Level.TASK and row.parent_id in milestone_ids]
