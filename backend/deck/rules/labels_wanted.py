"""When a project is told to put labels on its tasks: it holds more open tasks than `LABELS_WANTED_OVER` and at least one of them has no label. The labels are what
gathers the tasks of a project that grew (the kanban and the gantt cut a project by them), so the owner is told in `tabs deck mine` under the rows off the rules
until each open task has one. Pure. Used by `service/follow_service.py`.
"""
from __future__ import annotations

from typing import Collection, Sequence

from backend.deck.item import Item
from backend.deck.rules.thresholds import LABELS_WANTED_OVER
from backend.deck.vocabulary import CLOSED_STATES, Level, State

LABELS_WANTED = "labels_wanted"


def labels_wanted(project: Item, items: Sequence[Item], labelled: Collection[int]) -> list[str]:
    """`[LABELS_WANTED]` when `project` holds more than `LABELS_WANTED_OVER` open tasks (a task just under it that is neither closed nor provisional) and one of them
    is not in `labelled` (the ids of the rows that hold a label); else nothing."""
    if project.level is not Level.PROJECT:
        return []
    open_tasks = [item for item in items if item.parent_id == project.id and item.level is Level.TASK
                  and item.state not in CLOSED_STATES and item.state is not State.PROVISIONAL]
    if len(open_tasks) > LABELS_WANTED_OVER and any(task.id not in labelled for task in open_tasks):
        return [LABELS_WANTED]
    return []
