"""Which stretches of which conversations a row's actuals are counted from, and how many hours of work a conversation shows.
A row is taken up by a `started` line of its record (the tab that wrote it, the conversation, the time). A stretch runs from
such a line to the done, cut where the same conversation took up another row, or the same row was taken up again by any
conversation, so that two rows worked in one conversation share its cost and the stretches never overlap. The hours are the
time between the answers of the conversation in the stretch, a long gap counting for no more than `ACTIVE_GAP_MAX_MINUTES`.
Pure. Used by `doors/actual_fill.py`.
"""
from __future__ import annotations

from datetime import datetime
from typing import NamedTuple, Sequence

from backend.deck.event import Event
from backend.deck.rules.dates import parse_time
from backend.deck.rules.thresholds import ACTIVE_GAP_MAX_MINUTES
from backend.deck.vocabulary import EventKind

SECONDS_PER_HOUR = 3600.0
SECONDS_PER_MINUTE = 60.0


class StartPoint(NamedTuple):
    """A row was taken up by `tab`, working in the conversation `session`, at `at`."""

    at: datetime
    item_id: int
    tab: str
    session: str


class WorkSpan(NamedTuple):
    """The stretch `start` to `end` of the conversation `session` of `tab`, counted for one row."""

    tab: str
    session: str
    start: datetime
    end: datetime


def start_points(events: Sequence[Event]) -> list[StartPoint]:
    """The `started` lines of `events` that name a conversation and a time, in the order of their times."""
    found = []
    for event in events:
        session, at = event.payload.get("session_id"), parse_time(event.at)
        if event.kind is EventKind.STARTED and isinstance(session, str) and session.strip() and at is not None:
            found.append(StartPoint(at, event.item_id, event.writer_id, session))
    return sorted(found, key=lambda point: (point.at, point.item_id))


def work_spans(starts: Sequence[StartPoint], item_id: int, done_at: datetime) -> list[WorkSpan]:
    """The stretches counted for the row `item_id` done at `done_at`: one from each of its `started` lines, ended by the next
    line (of any row) of the same conversation or the next line of the same row (of any conversation), at the latest by the
    done. A stretch with no length is left out."""
    spans = []
    for point in starts:
        if point.item_id != item_id or point.at >= done_at:
            continue
        later = [other.at for other in starts if other.at > point.at and (other.session == point.session or other.item_id == item_id)]
        end = min([done_at, *later])
        if end > point.at:
            spans.append(WorkSpan(point.tab, point.session, point.at, end))
    return spans


def worked_hours(answer_times: Sequence[datetime], span: WorkSpan) -> float:
    """The hours of work in `span`: the time from its start through each answer in it, the time between two answers counted at
    most `ACTIVE_GAP_MAX_MINUTES`."""
    inside = sorted(moment for moment in answer_times if span.start <= moment < span.end)
    longest = ACTIVE_GAP_MAX_MINUTES * SECONDS_PER_MINUTE
    seconds = sum(min((later - earlier).total_seconds(), longest) for earlier, later in zip([span.start, *inside], inside))
    return seconds / SECONDS_PER_HOUR
