"""The changes a tab made on its own that the operator has not seen: the lines of the record marked `review` (`rules/approval_line.py`)
that no line of kind `reviewed` points at, newest first, and how many sittings they make (one for each tab and day, which is how the
screen puts them together). Pure. Used by `service/review_service.py`, `doors/your_turn.py` and `doors/push_look.py`.
"""
from __future__ import annotations

from typing import Sequence

from backend.deck.event import Event
from backend.deck.rules.approval_line import REVIEW_KEY
from backend.deck.rules.dates import local_day
from backend.deck.vocabulary import EventKind


def unseen_lines(lines: Sequence[Event]) -> list[Event]:
    """The lines marked `review` that no `reviewed` line names (by `event_id`), newest first."""
    seen = {line.payload.get("event_id") for line in lines if line.kind is EventKind.REVIEWED}
    marked = [line for line in lines if line.kind is not EventKind.REVIEWED and line.payload.get(REVIEW_KEY) is True and line.id not in seen]
    return sorted(marked, key=lambda line: (line.at, line.id), reverse=True)


def sitting_heads(unseen: Sequence[Event]) -> dict[tuple[str, str], Event]:
    """The sittings the lines make, each by its pair of the tab that wrote and the day (on this machine, `rules/dates.py` `local_day`) they were written,
    with the newest line of the sitting (`unseen` is newest first, so the first line of a pair is its newest)."""
    heads: dict[tuple[str, str], Event] = {}
    for line in unseen:
        heads.setdefault((line.writer_id, local_day(line.at) or line.at[:10]), line)
    return heads


def sitting_count(unseen: Sequence[Event]) -> int:
    """How many sittings the lines make."""
    return len(sitting_heads(unseen))
