"""The news that a row the operator asked for is done: a row that keeps the words of the operator's request (`request_text`), is not the operator's own, and was
moved to done by someone else. It stays among what the operator looks at for `DONE_NEWS_DAYS` days after it was done, until they mark it seen (a line of kind
`reviewed` that names the line that closed it, as for the changes a tab made on its own: `rules/review_lines.py`). Pure over the rows and their record.
Used by `service/review_service.py` and `doors/your_turn.py`.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Collection, Iterable, Mapping, Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.dates import parse_time
from backend.deck.rules.required_fields import is_blank
from backend.deck.vocabulary import OPERATOR, EventKind, State, WriterKind

# How long the news of a row done stays after it was done, when the operator does not mark it seen.
DONE_NEWS_DAYS = 14


def is_asked_for_and_done(item: Item) -> bool:
    """Whether `item` is a row the operator asked for (it keeps their words) that is done and not their own to do."""
    return item.state is State.DONE and not is_blank(item.request_text) and item.assignee != OPERATOR


def closing_line(events: Sequence[Event]) -> Event | None:
    """The last line of a row's record that moved it to done, written by someone other than the operator; None when there is none."""
    moves = [event for event in events if event.kind is EventKind.STATE_CHANGED and event.payload.get("to") == State.DONE.value]
    last = max(moves, key=lambda event: (event.at, event.id), default=None)
    return None if last is None or last.writer_kind is WriterKind.HUMAN else last


def seen_lines(reviews: Iterable[Event]) -> frozenset[int]:
    """The numbers of the lines the operator marked seen (`reviewed` lines name them by `event_id`)."""
    return frozenset(line.payload.get("event_id") for line in reviews if line.kind is EventKind.REVIEWED)


def done_news(items: Iterable[Item], events_by_item: Mapping[int, Sequence[Event]], seen: Collection[int], now: datetime) -> list[Event]:
    """The lines that closed the rows `items` the operator asked for and has not marked seen, newest first, for `DONE_NEWS_DAYS` days after the close."""
    found: list[Event] = []
    for item in items:
        if not is_asked_for_and_done(item):
            continue
        line = closing_line(events_by_item.get(item.id or 0, ()))
        stamp = parse_time(line.at) if line is not None else None
        if line is not None and line.id not in seen and stamp is not None and now - stamp < timedelta(days=DONE_NEWS_DAYS):
            found.append(line)
    return sorted(found, key=lambda line: (line.at, line.id), reverse=True)
