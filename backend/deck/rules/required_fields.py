"""What a row must hold, by level, and where each level may sit. Pure: it takes a row
and its parent and answers with the codes of what is wrong, an empty list when nothing is. A row in the state
`provisional` (and a cancelled one) may leave the required fields empty; the rest is still checked. A row put away as
`someday` holds no due or deadline. A task or subtask is asked for its three estimates when it enters `doing` and for its
three actuals when it enters `done` (`entry_value_problems`), not while it stays there; a standing row and a question of the
operator's are not asked. A task is made, and moved, under a project, a theme or a milestone, and a project under a theme or a milestone (`given_parent_problems`); a theme is made, and
confirmed, with an owner (`given_owner_problems`), while an old theme with none stays as it is and may still be written and moved. Used by
`service/item_service.py`, `service/item_insert.py` and `rules/state_moves.py`.
"""
from __future__ import annotations

from typing import Any, Mapping

from backend.deck.item import ACTUAL_FIELDS, DATE_FIELDS, ESTIMATE_FIELDS, Item
from backend.deck.rules.dates import is_valid_date
from backend.deck.rules.done_check_rules import check_problems
from backend.deck.rules.due_follows import follow_problems
from backend.deck.rules.submission_rules import shape_problems
from backend.deck.vocabulary import OPERATOR, Level, State

# The levels a row of each level may sit under (by `parent_id`): a theme and a milestone under a theme (the first of its themes; the later ones are lines of
# `LinkKind.THEME`), a project under a theme or a milestone (its first one; the later ones are lines of `LinkKind.THEME` and `LinkKind.MILESTONE`), a task under a
# project, a theme or a milestone (one parent, by `parent_id`; a task is never tied to a milestone by a line, which would count a task of a project twice), a subtask under a task.
PARENT_LEVELS: dict[Level, tuple[Level, ...]] = {
    Level.MILESTONE: (Level.GOAL,),
    Level.GOAL: (Level.GOAL,),
    Level.PROJECT: (Level.GOAL, Level.MILESTONE),
    Level.TASK: (Level.PROJECT, Level.GOAL, Level.MILESTONE),
    Level.SUBTASK: (Level.TASK,),
}
# The levels that may have no parent at all: a milestone and a theme stand on their own; a project and a task with no parent are the old rows, which stay as they are
# and may still be written and moved (`given_parent_problems` refuses a new one and a move to no parent).
PARENTLESS_LEVELS = frozenset({Level.MILESTONE, Level.GOAL, Level.PROJECT, Level.TASK})
# The levels a new row, and a row moved to another parent, must give a parent.
MUST_HAVE_PARENT = frozenset({Level.PROJECT, Level.TASK})
# The states in which the required fields are asked for.
CHECKED_STATES = frozenset({State.TODO, State.DOING, State.WAITING, State.REVIEW, State.SOMEDAY, State.DONE})


def is_blank(value: object) -> bool:
    """True for `None`, an empty or all-space text and an empty list."""
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    return not value


def item_problems(item: Item, parent: Item | None) -> list[str]:
    """The codes of everything wrong with `item` sitting under `parent`: its place, its dates, the fields kept for other
    levels, and, in a state that asks for them, the fields its level must hold."""
    problems: list[str] = []
    if is_blank(item.title):
        problems.append("empty_title")
    problems += _placement_problems(item, parent)
    problems += [f"invalid_date:{name}" for name in DATE_FIELDS if getattr(item, name) and not is_valid_date(getattr(item, name))]
    problems += [f"negative_amount:{name}" for name in (*ESTIMATE_FIELDS, *ACTUAL_FIELDS)
                 if (getattr(item, name) or 0) < 0]
    problems += _level_only_problems(item)
    problems += check_problems(item)
    problems += follow_problems(item)
    problems += shape_problems(item)
    if item.state is State.CANCELLED and is_blank(item.cancel_reason):
        problems.append("cancel_reason_required")
    if item.state is State.SOMEDAY and (item.due or item.deadline):
        problems.append("someday_has_no_dates")
    if is_blank(item.source_name) != is_blank(item.source_id):
        problems.append("source_needs_name_and_id")
    if item.state in CHECKED_STATES:
        problems += [f"missing_field:{name}" for name in _required_names(item)]
        if item.deadline and is_blank(item.due):
            problems.append("deadline_needs_due")
        if item.level is Level.TASK and item.state is State.DONE and is_blank(item.done_evidence):
            problems.append("evidence_required")
    return problems


def _placement_problems(item: Item, parent: Item | None) -> list[str]:
    wanted = PARENT_LEVELS[item.level]
    if not wanted:
        return ["parent_not_allowed"] if parent is not None else []
    if parent is None and item.parent_id is not None:
        return ["not_found:parent"]
    if parent is None and item.level in PARENTLESS_LEVELS:
        return []
    if parent is None or parent.level not in wanted:
        return [f"parent_must_be:{'_or_'.join(level.value for level in PARENT_LEVELS[item.level])}"]
    return []


def given_parent_problems(item: Item, parent: Item | None) -> list[str]:
    """The codes for the parent a row is made under or moved to: a task or a project with no parent is `missing_field:parent`, a task under a row that is
    neither a project, a theme nor a milestone is `parent_must_be:project_or_goal_or_milestone`, a project under a row that is neither a theme nor a milestone is
    `parent_must_be:goal_or_milestone`; the other levels are as `item_problems` says. Asked of a new row and of a move to another parent, never of a row that stays."""
    if item.level in MUST_HAVE_PARENT and parent is None and item.parent_id is None:
        return ["missing_field:parent"]
    wanted = PARENT_LEVELS[item.level]
    if item.level in MUST_HAVE_PARENT and parent is not None and parent.level not in wanted:
        return [f"parent_must_be:{'_or_'.join(level.value for level in wanted)}"]
    return []


def given_owner_problems(item: Item) -> list[str]:
    """`missing_field:owner` for a theme with no owner that is made or confirmed (a standing theme of an older book holds none and is not asked). Asked of a new row and of a provisional row that is confirmed, never of a row that stays
    (`item_problems` does not ask a theme for its owner, so an old theme with none may still be written and moved, as an old project with no parent is) and never by the pass
    of the deploy that tells the rows that do not fit the rules."""
    return ["missing_field:owner"] if item.level is Level.GOAL and item.permanent_key is None and is_blank(item.owner) else []


def with_operator_owner(fields: Mapping[str, Any]) -> dict[str, Any]:
    """`fields` of a row the operator makes on the screen, with `owner` set to `operator` when the row is a theme and names no owner; unchanged otherwise."""
    if fields.get("level") in (Level.GOAL, Level.GOAL.value) and is_blank(fields.get("owner")):
        return {**fields, "owner": OPERATOR}
    return dict(fields)


def _level_only_problems(item: Item) -> list[str]:
    """Fields that only some levels carry: refused where they do not belong."""
    problems: list[str] = []
    if item.health is not None and item.level not in (Level.GOAL, Level.PROJECT):
        problems.append("health_only_goal_or_project")
    if item.level is Level.GOAL and any(getattr(item, name) is not None for name in (*ESTIMATE_FIELDS, *ACTUAL_FIELDS)):
        problems.append("goal_has_no_estimate")
    if item.level is Level.MILESTONE and any(getattr(item, name) is not None for name in (*ESTIMATE_FIELDS, *ACTUAL_FIELDS)):
        problems.append("milestone_has_no_estimate")
    if item.counterpart_tab is not None and not (_is_operator_subtask(item) or item.level is Level.TASK):
        problems.append("counterpart_only_operator_subtask_or_task")
    return problems


def _is_operator_subtask(item: Item) -> bool:
    return item.level is Level.SUBTASK and item.assignee == OPERATOR


def _required_names(item: Item) -> list[str]:
    """The names of the required fields of `item`'s level that are empty."""
    if item.level is Level.GOAL:
        # A theme goes on with no end day: it holds no date to ask for (a milestone is what holds a day).
        names = ["done_condition"]
    elif item.level is Level.PROJECT:
        names = ["owner", "deliverable", "done_condition", "purpose"]
    elif item.level is Level.MILESTONE:
        # A milestone is the day something is to be done: its day (`due`), what makes it done and the tier that holds it.
        names = ["owner", "due", "done_condition"]
    else:
        names = ["assignee", "done_condition"]
        if _is_operator_subtask(item):
            names += [] if item.state is State.SOMEDAY else ["due"]
    return [name for name in names if is_blank(getattr(item, name))]


def entry_value_problems(item: Item) -> list[str]:
    """The `missing_field:<name>` codes of a task or subtask that enters `doing` without an estimate or enters `done` without an
    actual. Asked when the state is entered (a move, a row made in `doing`), never of a row that stays where it is. A value of 0 is
    a value: only a value never written is missing. A standing row and a subtask that asks the operator are not asked."""
    if item.level not in (Level.TASK, Level.SUBTASK) or item.permanent_key is not None or _is_operator_subtask(item):
        return []
    wanted = ESTIMATE_FIELDS if item.state is State.DOING else ACTUAL_FIELDS if item.state is State.DONE else ()
    return [f"missing_field:{name}" for name in wanted if getattr(item, name) is None]
