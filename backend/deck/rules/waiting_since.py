"""When a row began to wait for the operator, read from the record of the row: the last line that made it wait for them (a task that asks has `waiting_on` written as the operator, a milestone Deck asks about has its question put, a
request made for them was given to them or made for them, a row was put out for them to review), else the time it was made. Pure: it takes the lines of the record. Used by `doors/your_turn.py`, whose screen puts the
questions in the order of who has waited longest.
"""
from __future__ import annotations

from typing import Sequence

from backend.deck.event import Event
from backend.deck.vocabulary import OPERATOR, EventKind, State


def _says(payload: dict, field: str) -> bool:
    change = payload.get(field)
    return isinstance(change, dict) and str(change.get("to") or "").strip().lower() == OPERATOR


def waiting_since(events: Sequence[Event], made_at: str | None = None) -> str | None:
    """The time of the last line of `events` (oldest first) that put the row on the operator: `waiting_on` written as the operator, or the row given to the operator, or its creation as
    a request for them; `made_at` (the row's `created_at`) when the record says none, None when that is not known either."""
    for event in reversed(events):
        if event.kind is EventKind.STATE_CHANGED and event.payload.get("to") == State.REVIEW.value:
            return event.at
        if event.kind is EventKind.FIELDS_CHANGED and _says(event.payload, "reviewer"):
            return event.at
        if event.kind is EventKind.FIELDS_CHANGED and _says(event.payload, "waiting_on"):
            return event.at
        if event.kind is EventKind.FIELDS_CHANGED and (event.payload.get("question") or {}).get("to"):
            return event.at
        if event.kind is EventKind.ASSIGNEE_CHANGED and _says(event.payload, "assignee"):
            return event.at
        if event.kind is EventKind.CREATED:
            return event.at
    return made_at
