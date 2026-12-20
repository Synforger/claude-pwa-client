"""When a row was closed: the time of the last move to done or cancelled, else the time the row last changed; none for a row that is open."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.deck.event import Event
from backend.deck.rules.fork_keeping import closed_at
from backend.deck.vocabulary import EventKind, State, WriterKind
from backend.tests.deck.builders import operator_subtask

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def _moved(to: State, at: datetime, row: int = 7) -> Event:
    return Event(1, row, at.isoformat(), WriterKind.HUMAN, "operator", EventKind.STATE_CHANGED, {"from": "todo", "to": to.value})


def test_an_open_row_has_no_closing_time() -> None:
    assert closed_at(operator_subtask(id=7), []) is None


def test_the_last_move_to_the_closed_state_counts_and_a_cancel_counts_the_same() -> None:
    reopened = [_moved(State.DONE, NOW - timedelta(days=30)), _moved(State.DONE, NOW - timedelta(days=1))]
    assert closed_at(operator_subtask(id=7, state=State.DONE), reopened) == NOW - timedelta(days=1)
    cancelled = [_moved(State.CANCELLED, NOW - timedelta(days=8))]
    assert closed_at(operator_subtask(id=7, state=State.CANCELLED), cancelled) == NOW - timedelta(days=8)


def test_a_row_with_no_readable_closing_time_has_none() -> None:
    assert closed_at(operator_subtask(id=7, state=State.DONE, updated_at=""), []) is None
