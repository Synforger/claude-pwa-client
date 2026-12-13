"""How long a fork of Deck stays after its row is over: a week from the time the row was moved to done or cancelled (the last such move),
until the row is gone; an open row's fork stays."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.deck.event import Event
from backend.deck.rules.fork_keeping import FORK_KEEP_DAYS, closed_at, fork_is_over
from backend.deck.vocabulary import EventKind, State, WriterKind
from backend.tests.deck.builders import operator_subtask

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def _moved(to: State, at: datetime, row: int = 7) -> Event:
    return Event(1, row, at.isoformat(), WriterKind.HUMAN, "operator", EventKind.STATE_CHANGED, {"from": "todo", "to": to.value})


def test_an_open_row_keeps_its_fork_and_a_row_that_is_gone_loses_it() -> None:
    assert fork_is_over(operator_subtask(id=7), [], NOW) is False
    assert fork_is_over(None, [], NOW) is True


def test_a_closed_row_keeps_its_fork_for_a_week_from_its_last_move_to_closed() -> None:
    row = operator_subtask(id=7, state=State.DONE)
    just_under = [_moved(State.DONE, NOW - timedelta(days=FORK_KEEP_DAYS) + timedelta(minutes=1))]
    exactly = [_moved(State.DONE, NOW - timedelta(days=FORK_KEEP_DAYS))]
    assert fork_is_over(row, just_under, NOW) is False
    assert fork_is_over(row, exactly, NOW) is True


def test_the_last_move_to_the_closed_state_counts_and_a_cancel_counts_the_same() -> None:
    reopened = [_moved(State.DONE, NOW - timedelta(days=30)), _moved(State.DONE, NOW - timedelta(days=1))]
    assert closed_at(operator_subtask(id=7, state=State.DONE), reopened) == NOW - timedelta(days=1)
    cancelled = [_moved(State.CANCELLED, NOW - timedelta(days=8))]
    assert fork_is_over(operator_subtask(id=7, state=State.CANCELLED), cancelled, NOW) is True


def test_a_row_with_no_readable_closing_time_keeps_its_fork() -> None:
    row = operator_subtask(id=7, state=State.DONE, updated_at="")
    assert closed_at(row, []) is None and fork_is_over(row, [], NOW) is False
