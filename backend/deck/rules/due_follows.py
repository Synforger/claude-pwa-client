"""What a due day is fitted to, and so whether it is sure or only an estimate. A due day that was fitted to something carries it in `due_follows`: `deadline:<row>` (the
deadline of that row), `event:<id of an event>` (the time of that event of a calendar), `after:<row>` (the due day of the row it comes after) or `operator` (the operator said the
day). A due day with none is an estimate (`due_kind`). Pure: it reads the text and the rows it is given; that the row or the event is there is the service's to look at. Used by
`rules/why_end_rules.py`, `rules/follow_moves.py`, `doors/row_view.py` and `routes/`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.item import Item

OPERATOR_FOLLOW = "operator"
DEADLINE_KIND = "deadline"
EVENT_KIND = "event"
AFTER_KIND = "after"
KINDS_OF_TARGET = (DEADLINE_KIND, EVENT_KIND, AFTER_KIND)
SURE = "sure"
ESTIMATE = "estimate"


def _is_empty(text: str | None) -> bool:
    """Whether a text is missing or only spaces (the rule of `required_fields.is_blank`, which this file cannot import: that file asks `follow_problems`)."""
    return not (text or "").strip()


@dataclass(frozen=True, slots=True)
class Follow:
    """A due day fitted to `kind` (`deadline`, `event`, `after`, or `operator`, which has no target); `target` is the number of the row, or the id of the event."""

    kind: str
    target: str = ""

    @property
    def line(self) -> str:
        return self.kind if self.kind == OPERATOR_FOLLOW else f"{self.kind}:{self.target}"


def parse_follow(text: str | None) -> Follow | str:
    """The follow the text says, or the reason it is none (`unreadable`, `unknown_kind`, `target_form`)."""
    word = (text or "").strip()
    if word == OPERATOR_FOLLOW:
        return Follow(OPERATOR_FOLLOW)
    kind, colon, target = word.partition(":")
    if not colon:
        return "unreadable"
    if kind not in KINDS_OF_TARGET:
        return "unknown_kind"
    if not target.strip() or any(mark.isspace() for mark in target):
        return "target_form"
    if kind != EVENT_KIND and not target.isdigit():
        return "target_form"
    return Follow(kind, target)


def follow_problems(item: Item) -> list[str]:
    """`invalid_due_follows:<reason>` for a `due_follows` that is none of the four forms, and `due_follows_needs_due` for one on a row with no due day."""
    if _is_empty(item.due_follows):
        return []
    found = parse_follow(item.due_follows)
    problems = [f"invalid_due_follows:{found}"] if isinstance(found, str) else []
    if _is_empty(item.due):
        problems.append("due_follows_needs_due")
    if isinstance(found, Follow) and found.kind != EVENT_KIND and found.kind != OPERATOR_FOLLOW and item.id is not None and found.target == str(item.id):
        problems.append("invalid_due_follows:itself")
    return problems


def due_kind_of(item: Item) -> str | None:
    """`sure` for a due day fitted to something, `estimate` for one that was not; None for a row with no due day."""
    if _is_empty(item.due):
        return None
    return SURE if not _is_empty(item.due_follows) else ESTIMATE


def with_operator_follow(fields: dict, *, said_by_operator: bool, has_follow: bool = False) -> dict:
    """`fields` of a write, with `due_follows` set to `operator` when the write names a due day with the operator's words (the operator on the screen, or a tab that carries their words)
    and says no follow of its own; unchanged otherwise (also when the write names no due day)."""
    if not said_by_operator or has_follow or "due_follows" in fields or _is_empty(fields.get("due")):
        return dict(fields)
    return {**fields, "due_follows": OPERATOR_FOLLOW}
