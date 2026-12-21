"""One question put to the operator on a row, as a value: what it asks, how it is asked, and its answer once there is one. A row keeps the history of
its questions (`store/question_rows.py`, newest last); the last of them is what the row's own fields (`recommendation`, `answer` and the rest, see `item.py`)
show. Used by `store/question_rows.py`, `rules/question_of_item.py` and `doors/question_history.py`.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any


@dataclass(frozen=True, slots=True)
class Question:
    """A question of a row. `title` is the question itself (the words the operator reads), `since_last`, `now_state` and `outcomes` the three sentences it
    is asked with, `recommendation` and `conclusion` what the asker advises and why, `candidates` the choices (`outcomes` has one sentence for each,
    in the same order). `question_due` is the day the answer is due, `needs_human` whether only a human may answer. `asked_by` is the tab that asked,
    `asked_at` and `answered_at` are times with an offset, `answered_by` is who wrote the answer; an `answer` of `None` is a question that waits."""

    id: int | None = None
    item_id: int = 0
    title: str = ""
    since_last: str | None = None
    now_state: str | None = None
    outcomes: tuple[str, ...] = ()
    candidates: tuple[str, ...] = ()
    recommendation: str | None = None
    conclusion: str | None = None
    question_due: str | None = None
    needs_human: bool = False
    asked_by: str | None = None
    asked_at: str = ""
    answer: str | None = None
    answered_by: str | None = None
    answered_at: str | None = None

    def with_changes(self, **changes: Any) -> Question:
        """A copy with the named fields replaced."""
        return replace(self, **changes)
