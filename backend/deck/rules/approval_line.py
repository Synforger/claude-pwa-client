"""The line between what a tab does by itself and what it does only on the operator's word, in the three boxes of the decision line
(`rules/always.md § 判断の線` of the agent's folder). **Box 1, written without a word**: progress, a due day inside every deadline above
it, tasks and subtasks added to a project, the order of tasks, the words of a subtask, a new assignee, the subtask a tab asked for
cancelled. **Box 2, written and told**: the title, the done condition and the deliverable of a task or a project, the overview of a goal
(a theme), cancelling a task or a project, the order of the projects of a goal. The write goes in at once and its line of the record is marked
`review` (`reviewed_*`), for the operator to see and to take back. **Box 3, waiting for the operator**: a write that answers to none
of the above is refused as `needs_approval:<field or move>` unless it carries the operator's words (`has_grounds`): a deadline put, moved or
taken off; the title, the done condition and the cancel of a row the operator asked for or made (`Requester`); making a goal or a project, a goal's title
and done condition, the order of the goals. A row still `provisional` is the tab's own proposal, so it is not asked while it is one.
Cancelling is the asking side's: a tab that was given a row cannot cancel it (`not_the_requester`). Pure. Used by
`service/item_insert.py`, `service/item_service.py` and `rules/deadline_rules.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.dates import is_valid_date
from backend.deck.vocabulary import EventKind, Level, State, WriterKind
from backend.deck.writer import Writer

NEEDS_APPROVAL = "needs_approval"
NOT_THE_REQUESTER = "not_the_requester"
# The mark a line of the record carries when a tab wrote it on its own and the operator is to be told (box 2).
REVIEW_KEY = "review"
# The words of a row that make what was asked: the title and the done condition. A project's deliverable is told too.
GUARDED_TEXT_FIELDS = ("title", "done_condition")
PROJECT_REVIEWED_FIELDS = ("deliverable",)
# The words of a goal (a theme) a tab writes at once and the operator is told of: its overview. Its title and done condition are asked.
GOAL_REVIEWED_FIELDS = ("overview",)
# The levels whose words and cancel are told (not asked) when the operator did not ask for the row.
LEVELS_TOLD = frozenset({Level.PROJECT, Level.TASK})


def has_grounds(writer: Writer) -> bool:
    """Whether the write is on the operator's word: the operator's own write, or a tab's that carries the operator's own words,
    which the backend found in the conversation of the tab (`Writer.operator_said`, made at the door by `doors/operator_words.py`;
    a tab cannot write them itself). The one place that decides it."""
    return writer.answers_for_human


@dataclass(frozen=True, slots=True)
class Requester:
    """Who asked for a row: the operator (`human`, a row made or given by the operator or on the operator's words), or a tab's tier."""

    human: bool
    tier: str | None = None


def requester_of(events: Sequence[Event]) -> Requester | None:
    """Who asked for the row the record `events` belongs to: whoever made it or last gave it to its assignee. `None` for a record
    that does not say (a line written before the record kept the tier)."""
    for event in reversed(events):
        if event.kind not in (EventKind.CREATED, EventKind.ASSIGNEE_CHANGED):
            continue
        if event.writer_kind is WriterKind.HUMAN or event.payload.get("operator_said"):
            return Requester(human=True)
        return Requester(human=False, tier=event.payload.get("by_tier"))
    return None


def writer_words(writer: Writer) -> dict[str, str]:
    """What a line of the record keeps of who asked: the tier of the writing tab (`by_tier`) and the operator's words it wrote on
    (`operator_said`), so that `requester_of` can tell later who asked for the row."""
    return {**({"by_tier": writer.tier} if writer.tier else {}), **({"operator_said": writer.operator_said} if writer.operator_said else {})}


def is_own_proposal(before: Item | None, after: Item) -> bool:
    """Whether the write only shapes a proposal: the row is made `provisional`, or stays so."""
    return after.state is State.PROVISIONAL and (before is None or before.state is State.PROVISIONAL)


def _asked_by_operator(requester: Requester | None) -> bool:
    return requester is not None and requester.human


def _is_the_tabs_own(writer: Writer) -> bool:
    """Whether a write is a tab's own decision: not the operator's, and not on the operator's words."""
    return not has_grounds(writer)


def create_problems(item: Item, writer: Writer, *, standing: bool) -> list[str]:
    """`needs_approval:make_goal`, `needs_approval:make_project` or `needs_approval:make_milestone` for a tab that makes a goal, a project or a milestone
    with no word of the operator's, unless it makes it `provisional` (a proposal) or it is a standing row."""
    if standing or has_grounds(writer) or item.state is State.PROVISIONAL:
        return []
    if item.level is Level.GOAL:
        return [f"{NEEDS_APPROVAL}:make_goal"]
    if item.level is Level.MILESTONE:
        return [f"{NEEDS_APPROVAL}:make_milestone"]
    return [f"{NEEDS_APPROVAL}:make_project"] if item.level is Level.PROJECT else []


def edit_problems(before: Item, after: Item, requester: Requester | None, writer: Writer) -> list[str]:
    """`needs_approval:<field>` for the title and the done condition of a goal, and of a row the operator asked for or made, that a tab
    changes with no word of the operator's. The words of the other rows are the tab's (told: `reviewed_fields`). A proposal is not asked."""
    if has_grounds(writer) or is_own_proposal(before, after):
        return []
    if before.level is not Level.GOAL and not _asked_by_operator(requester):
        return []
    return [f"{NEEDS_APPROVAL}:{name}" for name in GUARDED_TEXT_FIELDS if (getattr(before, name) or None) != (getattr(after, name) or None)]


def reviewed_fields(before: Item, after: Item, requester: Requester | None, writer: Writer) -> frozenset[str]:
    """The fields of this write that are told to the operator: the title and the done condition of a task or a project, the
    deliverable of a project and the overview of a goal, that a tab changes on its own (not the title and the condition of the
    operator's row or of a goal, which are asked, and not a proposal)."""
    if has_grounds(writer) or is_own_proposal(before, after):
        return frozenset()
    if before.level is Level.GOAL:
        names: tuple[str, ...] = GOAL_REVIEWED_FIELDS
    elif before.level in LEVELS_TOLD:
        names = (*(() if _asked_by_operator(requester) else GUARDED_TEXT_FIELDS), *(PROJECT_REVIEWED_FIELDS if before.level is Level.PROJECT else ()))
    else:
        return frozenset()
    return frozenset(name for name in names if (getattr(before, name) or None) != (getattr(after, name) or None))


def due_range_problems(before: Item | None, after: Item, ancestors: Sequence[Item], writer: Writer) -> list[str]:
    """`due_after_deadline` and `due_after_parent_deadline` for a due day a tab puts after the deadline of the row or after the
    earliest deadline above it: a tab moves a due day by itself, but only inside every deadline. Asked of a write that touches the
    due day; the operator, and a tab on the operator's word, are not asked."""
    if has_grounds(writer) or not after.due or not is_valid_date(after.due):
        return []
    if before is not None and (before.due or None) == (after.due or None):
        return []
    problems: list[str] = []
    if after.deadline and after.due > after.deadline:
        problems.append("due_after_deadline")
    if (limits := [above.deadline for above in ancestors if above.deadline]) and after.due > min(limits):
        problems.append("due_after_parent_deadline")
    return problems


def cancel_problems(before: Item, ancestors: Sequence[Item], writer: Writer, requester: Requester | None) -> list[str]:
    """What stops a tab from cancelling `before` with no word of the operator's. A proposal may be cancelled; a goal is closed by the
    operator only (`state_moves.py`). A row the operator asked for or made is not the tab's to cancel (`needs_approval:cancel`). The subtask
    a task's assignee asked for may be cancelled by that assignee only; a task or a project may be cancelled by the tab that asked for it
    (or by one that does not know who did), told to the operator (`cancel_is_reviewed`), and when another tab asked for it, the one it was
    given to returns it to that tab instead (`not_the_requester`)."""
    if has_grounds(writer) or before.state is State.PROVISIONAL or before.level is Level.GOAL:
        return []
    if before.level is Level.SUBTASK:
        task = ancestors[0] if ancestors else None
        if task is None or writer.tier is None or writer.tier != task.assignee:
            return [NOT_THE_REQUESTER]
    if _asked_by_operator(requester):
        return [f"{NEEDS_APPROVAL}:cancel"]
    if before.level is not Level.SUBTASK and requester is not None and requester.tier is not None and requester.tier != writer.tier:
        return [NOT_THE_REQUESTER]
    return []


def cancel_is_reviewed(before: Item, writer: Writer) -> bool:
    """Whether a cancel that `cancel_problems` let through is told to the operator: a tab cancels a task or a project on its own."""
    return _is_the_tabs_own(writer) and before.state is not State.PROVISIONAL and before.level in LEVELS_TOLD


def reorder_problems(children: Sequence[Item], writer: Writer) -> list[str]:
    """`needs_approval:reorder` for a tab that puts the goals in a new order with no word of the operator's."""
    if has_grounds(writer) or not any(child.level is Level.GOAL for child in children):
        return []
    return [f"{NEEDS_APPROVAL}:reorder"]


def reorder_is_reviewed(children: Sequence[Item], writer: Writer) -> bool:
    """Whether putting the projects of a goal in a new order is told to the operator: a tab does it on its own."""
    return _is_the_tabs_own(writer) and any(child.level is Level.PROJECT for child in children)
