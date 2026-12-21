"""What a project, a milestone and a theme come to from the rows under them, as the JSON a row of the list carries: `derived_state`, `progress` and `situation` (a project's and a
milestone's; null where a level has none) and `theme_counts` (a theme's, in their place: how many rows under it are open and how many are late). Pure. Used by `doors/book_reader.py`.
"""
from __future__ import annotations

from typing import Any, Mapping

from backend.deck.rules.derived_progress import Derived
from backend.deck.rules.situation import Situation
from backend.deck.rules.theme_counts import ThemeCounts


def progress_fields(item_id: int, derived: Mapping[int, Derived], situations: Mapping[int, Situation], theme_counts: Mapping[int, ThemeCounts]) -> dict[str, Any]:
    """The four words of a row that are worked out, not kept: `derived_state`, `progress`, `situation` and `theme_counts`; each null for a row the level of which has none."""
    found, situation, counts = derived.get(item_id), situations.get(item_id), theme_counts.get(item_id)
    return {"derived_state": None if found is None else found.state.value,
            "progress": None if found is None else {"done": found.progress.done, "total": found.progress.total, "doing": found.progress.doing,
                                                    "waiting": found.progress.waiting, "todo": found.progress.todo,
                                                    "estimate_pct": found.progress.estimate_pct, "actual_pct": found.progress.actual_pct},
            "situation": None if situation is None else {"level": situation.level.value, "why": list(situation.why)},
            "theme_counts": None if counts is None else {"open": counts.open, "late": counts.late}}
