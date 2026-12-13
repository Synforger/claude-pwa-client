"""Who may put, change or take off the deadline of a row, and what a deadline must carry: a deadline is a promise, so a tab
may put one only on a row that has none, and only the operator moves or removes one that is there; every write that puts a
deadline names who it was promised to (`deadline_with`). A row that already holds a deadline with no `deadline_with` is left
alone until a write touches its deadline. A task or subtask under a row that holds a deadline or a due day must hold a due day
(`parent_date_problems`), and not one after that deadline. Pure. Used by `rules/edit_rules.py` and `service/item_insert.py`.
"""
from __future__ import annotations

from backend.deck.item import Item
from backend.deck.rules.required_fields import CHECKED_STATES, is_blank
from backend.deck.vocabulary import Level, State
from backend.deck.writer import Writer


def deadline_problems(before: Item | None, after: Item, writer: Writer) -> list[str]:
    """`deadline_fixed` for a tab that changes or removes a deadline that is there, and `deadline_with_required` for a write
    that leaves a deadline with nobody named. `before` is `None` for a row being made. A write that leaves the deadline as it
    was is not asked."""
    old = (before.deadline if before is not None else None) or None
    if (after.deadline or None) == old:
        return []
    problems: list[str] = []
    if old is not None and not writer.is_human:
        problems.append("deadline_fixed")
    if after.deadline and is_blank(after.deadline_with):
        problems.append("deadline_with_required")
    return problems


def parent_date_problems(before: Item | None, after: Item, parent: Item | None) -> list[str]:
    """`missing_field:due` for a task or subtask under a row that holds a deadline or a due day and has no due day of its own, and
    `due_after_parent_deadline` for a due day after the deadline of that row. Asked of a row being made (`before` is `None`) and
    of a write that touches the due day or the deadline; a row that is there and is written in some other way is left alone. A row
    in a state that holds no dates (`someday`) or asks for no fields, and a standing row, are not asked for a due day."""
    if parent is None or after.level not in (Level.TASK, Level.SUBTASK) or after.permanent_key is not None:
        return []
    if before is not None and (before.due or None) == (after.due or None) and (before.deadline or None) == (after.deadline or None):
        return []
    problems: list[str] = []
    if is_blank(after.due) and (parent.deadline or parent.due) and after.state in CHECKED_STATES and after.state is not State.SOMEDAY:
        problems.append("missing_field:due")
    if after.due and parent.deadline and after.due > parent.deadline:
        problems.append("due_after_parent_deadline")
    return problems
