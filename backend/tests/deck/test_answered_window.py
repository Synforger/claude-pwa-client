"""How long an answered row stays in your turn: `FORK_KEEP_DAYS` from the line of its record that moved it to done (the same days the done column of the kanban stays)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.deck.event import Event
from backend.deck.rules.answered_window import is_shown
from backend.deck.rules.fork_keeping import FORK_KEEP_DAYS
from backend.deck.vocabulary import EventKind, State, WriterKind
from backend.tests.deck.builders import subtask

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


def moved_to_done(at: datetime, item_id: int = 1) -> Event:
    return Event(1, item_id, at.isoformat(), WriterKind.HUMAN, "operator", EventKind.STATE_CHANGED, {"to": "done"})


def done(updated_at: str = "2026-12-13T11:00:00+00:00"):
    return subtask(id=1, state=State.DONE, updated_at=updated_at)


def test_a_row_is_shown_up_to_but_not_at_seven_days_from_its_last_move_to_done() -> None:
    assert FORK_KEEP_DAYS == 7
    assert is_shown(done(), [moved_to_done(NOW - timedelta(days=7) + timedelta(seconds=1))], NOW)
    assert not is_shown(done(), [moved_to_done(NOW - timedelta(days=7))], NOW)
    assert not is_shown(done(), [moved_to_done(NOW - timedelta(days=9)), moved_to_done(NOW - timedelta(days=8))], NOW)
    assert is_shown(done(), [moved_to_done(NOW - timedelta(days=9)), moved_to_done(NOW - timedelta(days=2))], NOW)


def test_a_row_with_no_readable_time_stays() -> None:
    assert is_shown(done(updated_at="not a time"), [], NOW)

