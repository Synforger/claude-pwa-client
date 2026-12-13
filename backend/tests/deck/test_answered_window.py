"""How long an answered row stays in your turn: seven days from the last move to done (the time a fork of Deck is kept after its
row is closed), a row whose time cannot be read stays, and a row that is not closed has no time."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.deck.event import Event
from backend.deck.rules.answered_window import ANSWERED_KEEP_DAYS, answered_at, is_shown
from backend.deck.vocabulary import EventKind, State, WriterKind
from backend.tests.deck.builders import subtask

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


def moved_to_done(at: datetime, item_id: int = 1) -> Event:
    return Event(1, item_id, at.isoformat(), WriterKind.HUMAN, "operator", EventKind.STATE_CHANGED, {"to": "done"})


def done(updated_at: str = "2026-12-13T11:00:00+00:00"):
    return subtask(id=1, state=State.DONE, updated_at=updated_at)


def test_the_time_is_the_last_line_that_moved_the_row_to_done() -> None:
    events = [moved_to_done(NOW - timedelta(days=9)), moved_to_done(NOW - timedelta(days=2))]
    assert answered_at(done(), events) == NOW - timedelta(days=2)


def test_the_row_last_changed_gives_the_time_when_no_line_says_it_and_an_open_row_has_none() -> None:
    assert answered_at(done("2026-12-10T08:00:00+00:00"), []) == datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)
    assert answered_at(subtask(id=1, state=State.TODO), [moved_to_done(NOW)]) is None


def test_a_row_is_shown_up_to_but_not_at_seven_days_and_one_with_no_readable_time_stays() -> None:
    assert ANSWERED_KEEP_DAYS == 7
    assert is_shown(done(), [moved_to_done(NOW - timedelta(days=7) + timedelta(seconds=1))], NOW)
    assert not is_shown(done(), [moved_to_done(NOW - timedelta(days=7))], NOW)
    assert is_shown(done(updated_at="not a time"), [], NOW)
