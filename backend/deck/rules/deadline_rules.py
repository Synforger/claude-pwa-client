"""Who may put, change or take off the deadline of a row, and what a deadline must carry: a deadline is a promise, so a tab
puts, moves or removes one only on the operator's word (`rules/approval_line.py`: `needs_approval:deadline`); every write that puts a
deadline names who it was promised to (`deadline_with`). A row that already holds a deadline with no `deadline_with` is left
alone until a write touches its deadline. A task or subtask under a row that holds a deadline or a due day must hold a due day
(`parent_date_problems`), and not one after the earliest deadline above it. Pure. Used by `rules/edit_rules.py` and `service/item_insert.py`.
"""
from __future__ import annotations

from typing import Sequence

from backend.deck.item import Item
from backend.deck.rules.approval_line import NEEDS_APPROVAL, has_grounds, is_own_proposal
from backend.deck.rules.dates import is_valid_date
from backend.deck.rules.required_fields import CHECKED_STATES, is_blank
from backend.deck.vocabulary import Level, State
from backend.deck.writer import Writer

# The states in which a task or subtask under a dated row must hold a due day (a someday row holds no date).
ASKED_FOR_DUE_STATES = CHECKED_STATES - {State.SOMEDAY}
# The states a row is brought back to from `someday`: the move asks for the due day then, as a made row is asked.
BROUGHT_BACK_STATES = frozenset({State.TODO, State.DOING})


def deadline_problems(before: Item | None, after: Item, writer: Writer) -> list[str]:
    """`needs_approval:deadline` for a tab that puts, changes or removes a deadline with no word of the operator's (a proposal that is
    still `provisional` is not asked), and `deadline_with_required` for a write that leaves a deadline with nobody named. `before` is `None` for a row being made. A write that leaves the deadline as it
    was is not asked."""
    old = (before.deadline if before is not None else None) or None
    if (after.deadline or None) == old:
        return []
    problems: list[str] = []
    if not has_grounds(writer) and not is_own_proposal(before, after):
        problems.append(f"{NEEDS_APPROVAL}:deadline")
    if after.deadline and is_blank(after.deadline_with):
        problems.append("deadline_with_required")
    return problems


def parent_date_problems(before: Item | None, after: Item, ancestors: Sequence[Item]) -> list[str]:
    """`missing_field:due` for a task or subtask with no due day when any row above it (its parent, that one's parent, up to the
    goal) holds a deadline or a due day, and `due_after_parent_deadline` for a due day after the earliest deadline above it.
    `ancestors` are the rows above `after`, nearest first. Asked of a row being made (`before` is `None`) and of a write that
    touches the due day or the deadline; a row that is there and is written in some other way is left alone. A row in a state that
    holds no dates (`someday`) or asks for no fields, and a standing row, are not asked for a due day."""
    if after.level not in (Level.TASK, Level.SUBTASK) or after.permanent_key is not None:
        return []
    if before is not None and (before.due or None) == (after.due or None) and (before.deadline or None) == (after.deadline or None):
        return []
    problems: list[str] = []
    if is_blank(after.due) and any(above.deadline or above.due for above in ancestors) and after.state in ASKED_FOR_DUE_STATES:
        problems.append("missing_field:due")
    deadlines = [above.deadline for above in ancestors if above.deadline]
    if after.due and is_valid_date(after.due) and deadlines and after.due > min(deadlines):
        problems.append("due_after_parent_deadline")
    return problems
