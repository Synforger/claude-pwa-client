"""Who may put, change or take off the deadline of a row, and what a deadline must carry: a deadline is a promise, so a tab
puts, moves or removes one only on the operator's word (`rules/approval_line.py`: `needs_approval:deadline`); every write that puts a
deadline names who it was promised to (`deadline_with`). A row that already holds a deadline with no `deadline_with` is left
alone until a write touches its deadline. A project, task or subtask under a theme must hold a due day, and under a row that holds a start, a due day or a deadline it must hold a start and a due day, inside
the span above it (`parent_date_problems`); a task directly under a milestone holds no due day after the milestone's (`task_after_milestone`). Pure. Used by `rules/edit_rules.py` and `service/item_insert.py`.
"""
from __future__ import annotations

from typing import Sequence

from backend.deck.item import Item
from backend.deck.rules.approval_line import NEEDS_APPROVAL, has_grounds, is_own_proposal
from backend.deck.rules.dates import is_valid_date, parse_date
from backend.deck.rules.required_fields import CHECKED_STATES, is_blank
from backend.deck.vocabulary import OPERATOR, Level, State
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
    """What keeps a project, task or subtask inside the span of the rows above it (its parent, that one's parent, up to the theme; a theme and a milestone are not kept in it, since a theme holds no day of its own and a milestone is a day of its own, and a milestone a project sits under by `parent_id` is not a span above it either;
    `ancestors` are the rows above `after`, nearest first). When a theme is above (the standing theme of an older book is not one), the row must hold a due day (`missing_field:due`): a theme holds no day of its own, so every row under it holds one. When any row above holds a start, a due day or a deadline, the row must hold
    a start (`missing_field:start_planned`) and a due day (`missing_field:due`), and it stays inside the span: its start not before the
    latest start above (`start_before_parent_start`) nor after the earliest deadline above (`start_after_parent_deadline`), its due day
    not before the latest start above (`due_before_parent_start`) nor after the earliest deadline above (`due_after_parent_deadline`).
    Asked of a row being made (`before` is `None`) and of a write that touches a start, the due day or the deadline; a row that is there and
    is written in some other way is left alone. A row in a state that holds no dates (`someday`) or asks for no fields, a question of the
    operator's (it has a due day but no start) and a standing row are not asked for what they lack."""
    if after.level in (Level.GOAL, Level.MILESTONE) or after.permanent_key is not None:
        return []
    milestone_problems = _milestone_day_problems(before, after, ancestors)
    if before is not None and _span_of(before) == _span_of(after):
        return milestone_problems
    problems: list[str] = milestone_problems
    ancestors = [above for above in ancestors if above.level is not Level.MILESTONE]
    dated = any(above.start_planned or above.due or above.deadline for above in ancestors)
    under_theme = any(above.level is Level.GOAL and above.permanent_key is None for above in ancestors)
    in_state = after.state in ASKED_FOR_DUE_STATES
    if (dated or under_theme) and in_state and is_blank(after.due):
        problems.append("missing_field:due")
    if dated and in_state and is_blank(after.start_planned) and after.assignee != OPERATOR:
        problems.append("missing_field:start_planned")
    starts = [above.start_planned for above in ancestors if above.start_planned and is_valid_date(above.start_planned)]
    deadlines = [above.deadline for above in ancestors if above.deadline]
    latest_start, earliest_deadline = max(starts, default=None), min(deadlines, default=None)
    for name, day in (("start", after.start_planned), ("due", after.due)):
        if not day or not is_valid_date(day):
            continue
        if latest_start and day < latest_start:
            problems.append(f"{name}_before_parent_start")
        if earliest_deadline and day > earliest_deadline:
            problems.append("due_after_parent_deadline" if name == "due" else "start_after_parent_deadline")
    return problems


def _milestone_day_problems(before: Item | None, after: Item, ancestors: Sequence[Item]) -> list[str]:
    """`task_after_milestone` for a task directly under a milestone that holds a due day after the milestone's. Asked of a task being made, moved to another parent and written with another due day;
    a task that stays with its due day is left alone, so a milestone moved to an earlier day does not freeze the tasks under it."""
    if after.level is not Level.TASK or not ancestors or ancestors[0].level is not Level.MILESTONE:
        return []
    if before is not None and before.parent_id == after.parent_id and before.due == after.due:
        return []
    task_day, milestone_day = parse_date(after.due), parse_date(ancestors[0].due)
    return ["task_after_milestone"] if task_day is not None and milestone_day is not None and task_day > milestone_day else []


def _span_of(item: Item) -> tuple[str | None, str | None, str | None]:
    """The three days a row's place in its parent's span depends on."""
    return (item.start_planned or None, item.due or None, item.deadline or None)
