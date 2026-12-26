"""What a project, a milestone and a theme come to from the rows under them, as the JSON a row of the list carries: `derived_state`, `progress` and `situation` (a project's and a
milestone's; null where a level has none; a project's `progress` counts its tasks, a milestone's its projects and its direct tasks, each done of all) and `theme_counts` (a theme's, in their place: how many rows under it are open and how many are late). Pure. Used by `doors/book_reader.py`.
"""
from __future__ import annotations

from typing import Any, Mapping

from backend.deck.rules.derived_progress import Derived
from backend.deck.rules.milestone_progress import MilestoneProgress
from backend.deck.rules.situation import Situation
from backend.deck.rules.theme_counts import ThemeCounts


def progress_fields(item_id: int, derived: Mapping[int, Derived], situations: Mapping[int, Situation], theme_counts: Mapping[int, ThemeCounts],
                    milestone_progress: Mapping[int, MilestoneProgress]) -> dict[str, Any]:
    """The four words of a row that are worked out, not kept: `derived_state`, `progress`, `situation` and `theme_counts`; each null for a row the level of which has none."""
    found, situation, counts, milestone = derived.get(item_id), situations.get(item_id), theme_counts.get(item_id), milestone_progress.get(item_id)
    return {"derived_state": None if found is None else found.state.value,
            "progress": _milestone_json(milestone) if milestone is not None else None if found is None else _project_json(found),
            "situation": None if situation is None else {"level": situation.level.value, "why": list(situation.why)},
            "theme_counts": None if counts is None else {"open": counts.open, "late": counts.late}}


def _project_json(found: Derived) -> dict[str, Any]:
    progress = found.progress
    return {"done": progress.done, "total": progress.total, "doing": progress.doing, "waiting": progress.waiting, "review": progress.review, "todo": progress.todo,
            "estimate_pct": progress.estimate_pct, "actual_pct": progress.actual_pct}


def _milestone_json(found: MilestoneProgress) -> dict[str, Any]:
    return {"projects": {"done": found.projects.done, "total": found.projects.total}, "tasks": {"done": found.tasks.done, "total": found.tasks.total}}
