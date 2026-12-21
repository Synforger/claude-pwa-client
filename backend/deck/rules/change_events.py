"""What the record says about a change of fields: which fields changed from what to what, one line for each field,
of the kind the record keeps for it (assignee, estimate, actual, dates, proof of done, answer, anything else). Pure. Used by
`service/item_service.py`.
"""
from __future__ import annotations

from typing import Any

from backend.deck.item import ACTUAL_FIELDS, ESTIMATE_FIELDS, Item
from backend.deck.vocabulary import EventKind

_DATES = ("start_planned", "start_actual", "due", "deadline", "deadline_with", "next_check")
# Fields the writer does not set by hand: a write that changes only these says nothing.
_SKIPPED = ("updated_at",)
_KIND_OF_FIELD: dict[str, EventKind] = {
    "assignee": EventKind.ASSIGNEE_CHANGED,
    "done_evidence": EventKind.EVIDENCE_CHANGED,
    "answer": EventKind.ANSWERED,
    **{name: EventKind.ESTIMATE_CHANGED for name in ESTIMATE_FIELDS},
    **{name: EventKind.ACTUAL_CHANGED for name in ACTUAL_FIELDS},
    **{name: EventKind.DATES_CHANGED for name in _DATES},
}


def _plain(value: Any) -> Any:
    """The value as the record keeps it (JSON): enums as their text, a tuple as a list."""
    if isinstance(value, tuple):
        return list(value)
    return getattr(value, "value", value)


def changed_fields(before: Item, after: Item, names: set[str] | frozenset[str]) -> dict[str, dict[str, Any]]:
    """`{field: {"from": ..., "to": ...}}` for each of `names` whose value differs."""
    return {
        name: {"from": _plain(getattr(before, name)), "to": _plain(getattr(after, name))}
        for name in sorted(names)
        if name not in _SKIPPED and getattr(before, name) != getattr(after, name)
    }


def field_events(before: Item, after: Item, names: set[str] | frozenset[str]) -> list[tuple[EventKind, dict[str, Any]]]:
    """One `(kind, {field: {"from", "to"}})` for each field of `names` that changed, in the order of the fields: a line of
    the record for each field that was changed."""
    return [
        (_KIND_OF_FIELD.get(name, EventKind.FIELDS_CHANGED), {name: change})
        for name, change in changed_fields(before, after, names).items()
    ]
