"""What a goal, a project and a milestone come to from the rows under them, as the JSON a row of the list carries: `derived_state`, `progress` and `situation` (null where a level
has none). Pure. Used by `doors/book_reader.py`.
"""
from __future__ import annotations

from typing import Any, Mapping

from backend.deck.rules.derived_progress import Derived
from backend.deck.rules.situation import Situation


def progress_fields(item_id: int, derived: Mapping[int, Derived], situations: Mapping[int, Situation]) -> dict[str, Any]:
    """The three words of a row that are worked out, not kept: `derived_state`, `progress` and `situation`; each null for a row the level of which has none."""
    found, situation = derived.get(item_id), situations.get(item_id)
    return {"derived_state": None if found is None else found.state.value,
            "progress": None if found is None else {"done": found.progress.done, "total": found.progress.total, "doing": found.progress.doing,
                                                    "waiting": found.progress.waiting, "todo": found.progress.todo,
                                                    "estimate_pct": found.progress.estimate_pct, "actual_pct": found.progress.actual_pct},
            "situation": None if situation is None else {"level": situation.level.value, "why": list(situation.why)}}
