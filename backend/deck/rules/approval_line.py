"""The line between what a tab does by itself and what it does only on the operator's word. By itself a tab moves the progress of
a row, adjusts a due day inside every deadline above it, adds tasks and subtasks to a project, orders the tasks, writes the
titles and conditions of its subtasks, hands a row to another tier, and cancels the subtask it asked for. On the operator's
word (`has_grounds`) it may do anything; without it, the rest is refused as `needs_approval:<field or move>`: making a goal or a
project, the title and the done condition of a goal, a project or a task (and the deliverable of a project), a deadline put,
moved or taken off, cancelling a task or a project, and the order of the goals and of the projects of a goal. A row still
`provisional` is the tab's own proposal, so it is not asked while it is one. Cancelling is the asking side's: a tab that was
given a row cannot cancel it (`not_the_requester`). Pure. Used by `service/item_insert.py`, `service/item_service.py` and
`rules/deadline_rules.py`.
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
# The words of a goal, a project and a task that make what was asked (the title and the done condition); a subtask's are the tab's.
GUARDED_TEXT_FIELDS = ("title", "done_condition")
LEVELS_WITH_GUARDED_TEXT = frozenset({Level.GOAL, Level.PROJECT, Level.TASK})
# The levels whose order is the operator's.
LEVELS_WITH_GUARDED_ORDER = frozenset({Level.GOAL, Level.PROJECT})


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


def create_problems(item: Item, writer: Writer, *, standing: bool) -> list[str]:
    """`needs_approval:make_goal` and `needs_approval:make_project` for a tab that makes one with no word of the operator's, unless
    it makes it `provisional` (a proposal) or it is a standing row."""
    if standing or has_grounds(writer) or item.state is State.PROVISIONAL:
        return []
    if item.level is Level.GOAL:
        return [f"{NEEDS_APPROVAL}:make_goal"]
    return [f"{NEEDS_APPROVAL}:make_project"] if item.level is Level.PROJECT else []


def edit_problems(before: Item, after: Item, requester: Requester | None, writer: Writer) -> list[str]:
    """`needs_approval:<field>` for each of the title and the done condition of a goal, a project and a task, and the deliverable of
    a project, that a tab changes with no word of the operator's. The title and the done condition of a subtask are guarded only
    when the operator asked for the row (`requester`). A proposal is not asked."""
    if has_grounds(writer) or is_own_proposal(before, after):
        return []
    names: list[str] = []
    if before.level in LEVELS_WITH_GUARDED_TEXT or (requester is not None and requester.human):
        names += GUARDED_TEXT_FIELDS
    if before.level is Level.PROJECT:
        names.append("deliverable")
    return [f"{NEEDS_APPROVAL}:{name}" for name in names if (getattr(before, name) or None) != (getattr(after, name) or None)]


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
    """What stops a tab from cancelling `before` with no word of the operator's. A proposal may be cancelled; a goal is closed by
    the operator only (`state_moves.py`). The subtask a task's assignee asked for may be cancelled by that assignee only, and not when
    the operator asked for it; a task or a project not at all (`needs_approval:cancel`), and when another tab asked for it, the one
    it was given to returns it to that tab instead (`not_the_requester`)."""
    if has_grounds(writer) or before.state is State.PROVISIONAL or before.level is Level.GOAL:
        return []
    asked_by_operator = requester is not None and requester.human
    if before.level is Level.SUBTASK:
        task = ancestors[0] if ancestors else None
        if task is None or writer.tier is None or writer.tier != task.assignee:
            return [NOT_THE_REQUESTER]
        return [f"{NEEDS_APPROVAL}:cancel"] if asked_by_operator else []
    if requester is not None and not requester.human and requester.tier is not None and requester.tier != writer.tier:
        return [NOT_THE_REQUESTER]
    return [f"{NEEDS_APPROVAL}:cancel"]


def reorder_problems(children: Sequence[Item], writer: Writer) -> list[str]:
    """`needs_approval:reorder` for a tab that puts the goals, or the projects of a goal, in a new order with no word of the operator's."""
    if has_grounds(writer) or not any(child.level in LEVELS_WITH_GUARDED_ORDER for child in children):
        return []
    return [f"{NEEDS_APPROVAL}:reorder"]
