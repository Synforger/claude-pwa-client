"""What a ticket says, read out of its lines: the facts `row_draft.py` makes a Deck row from. Pure: no backend, no file.
Used by `ticket_mover.py` and the tests.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

OPENED = "opened"
ASKED = "asked"
OPERATOR_LINE = "operator"
#: A ticket's state when it waits for the operator's answer to a question
WAITING_OPERATOR = "waiting-operator"
WAITING = "waiting"
CLOSED = "closed"


@dataclass(frozen=True, slots=True)
class AskFacts:
    """The last question the ticket put to the operator: the words, the recommendation to take as it stands, what it asks for
    (`decide`, `mac` or `report`) and the day it is due."""

    question: str
    recommendation: str | None
    kind: str
    due: str | None


@dataclass(frozen=True, slots=True)
class TicketFacts:
    """One ticket as far as a Deck row needs it. `body` is the request of its first line, `latest` the first line of what a tab
    wrote last ("" when no tab wrote any), `ask` the question it waits on (None when it asks nothing)."""

    ticket: str
    status: str
    title: str
    body: str
    due: str | None
    latest: str
    ask: AskFacts | None


def facts_of(summary: Mapping[str, Any], entries: Sequence[Mapping[str, Any]]) -> TicketFacts:
    """The facts of the ticket whose row of the list is `summary` and whose lines (as its holder reads them) are `entries`. A line
    the guard hid from the reader has no words, so it gives none."""
    readable = [entry for entry in entries if not entry.get("hidden")]
    first = next((entry for entry in readable if entry.get("kind") == OPENED), None)
    body = _text(first.get("text")) if first else ""
    title = _text(first.get("title")) if first else ""
    title = title or _text(summary.get("title")) or _first_line(body) or str(summary["id"])
    asked = [entry for entry in readable if entry.get("kind") == ASKED]
    return TicketFacts(
        ticket=str(summary["id"]), status=str(summary.get("status", "")), title=_first_line(title), body=body,
        due=_text(summary.get("due")) or None, latest=_latest_line(readable), ask=_ask_of(asked[-1]) if asked else None)


def _ask_of(entry: Mapping[str, Any]) -> AskFacts:
    return AskFacts(question=_text(entry.get("text")), recommendation=_text(entry.get("recommend")) or None,
                    kind=_text(entry.get("ask_kind")), due=_text(entry.get("due")) or None)


def _latest_line(entries: Sequence[Mapping[str, Any]]) -> str:
    """The first line of the last line a tab wrote with words in it (not the operator's words the tab quoted)."""
    for entry in reversed(entries):
        if entry.get("tab") and entry.get("kind") != OPERATOR_LINE and (words := _first_line(_text(entry.get("text")))):
            return words
    return ""


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _first_line(text: str) -> str:
    lines = text.strip().splitlines()
    return lines[0].strip() if lines else ""
