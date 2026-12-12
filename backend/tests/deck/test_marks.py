"""The warnings on a row, the review's five, and the health Deck advises."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from backend.deck.rules.health_advice import advised_health
from backend.deck.rules.marks import REVIEW_MARKS, all_marks, marks_of
from backend.deck.vocabulary import Health, Mark, State
from backend.tests.deck.builders import goal, project, task

TODAY = date(2026, 12, 12)
NOW = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
RECENT = (NOW - timedelta(hours=1)).isoformat()


def marks(item, parents=(), last_changed=None):
    rows = {row.id: row for row in (*parents, item)}
    return marks_of(item, rows, TODAY, NOW, last_changed)


def test_a_start_that_is_past_while_the_row_is_still_to_do_is_marked() -> None:
    assert marks(task(id=3, start_planned="2026-12-10", created_at=RECENT)) == [Mark.LATE_START]
    assert marks(task(id=3, start_planned="2026-12-10", state=State.DOING, created_at=RECENT)) == []
    assert marks(task(id=3, start_planned="2026-12-12", created_at=RECENT)) == []


def test_a_deadline_that_is_past_is_overdue_and_a_due_past_alone_is_the_weaker_mark() -> None:
    both = marks(task(id=3, deadline="2026-12-11", due="2026-12-10", created_at=RECENT))
    assert Mark.OVERDUE in both and Mark.DUE_PASSED not in both
    only_due = marks(task(id=3, due="2026-12-11", created_at=RECENT))
    assert Mark.DUE_PASSED in only_due and Mark.OVERDUE not in only_due
    assert not {Mark.OVERDUE, Mark.DUE_PASSED} & set(marks(task(id=3, due="2026-12-12", created_at=RECENT)))
    assert Mark.OVERDUE not in marks(task(id=3, deadline="2026-12-13", due="2026-12-12", created_at=RECENT))


def test_a_date_within_three_days_is_marked_and_four_days_ahead_is_not() -> None:
    assert Mark.DATE_SOON in marks(task(id=3, due="2026-12-15", created_at=RECENT))
    assert Mark.DATE_SOON in marks(task(id=3, deadline="2026-12-12", due="2026-12-12", created_at=RECENT))
    assert Mark.DATE_SOON not in marks(task(id=3, due="2026-12-16", created_at=RECENT))
    assert Mark.DATE_SOON not in marks(task(id=3, due="2026-12-10", created_at=RECENT))


def test_a_due_after_the_nearest_deadline_above_is_marked() -> None:
    above = goal(id=1, deadline="2026-12-20", due="2026-12-19")
    middle = project(id=2, parent_id=1)
    assert Mark.DUE_AFTER_DEADLINE in marks(task(id=3, parent_id=2, due="2026-12-21", created_at=RECENT), (above, middle))
    assert Mark.DUE_AFTER_DEADLINE not in marks(task(id=3, parent_id=2, due="2026-12-20", created_at=RECENT), (above, middle))


def test_the_nearest_deadline_above_is_the_one_that_counts() -> None:
    above = goal(id=1, deadline="2026-12-31", due="2026-12-30")
    middle = project(id=2, parent_id=1, deadline="2026-12-20", due="2026-12-19")
    assert Mark.DUE_AFTER_DEADLINE in marks(task(id=3, parent_id=2, due="2026-12-25", created_at=RECENT), (above, middle))


def test_a_task_open_more_than_three_days_is_marked_and_a_subtask_is_not() -> None:
    old = (NOW - timedelta(days=3, hours=1)).isoformat()
    assert Mark.OPEN_TOO_LONG in marks(task(id=3, created_at=old))
    assert Mark.OPEN_TOO_LONG not in marks(task(id=3, created_at=(NOW - timedelta(days=2)).isoformat()))
    assert Mark.OPEN_TOO_LONG not in marks(task(id=3, created_at=old, state=State.PROVISIONAL))


def test_a_size_outside_the_guide_is_marked_for_a_task_a_project_and_a_goal() -> None:
    assert Mark.SIZE_OFF_GUIDE in marks(task(id=3, estimate_hours=40.0, created_at=RECENT))
    assert Mark.SIZE_OFF_GUIDE in marks(task(id=3, estimate_hours=1.0, created_at=RECENT))
    assert Mark.SIZE_OFF_GUIDE not in marks(task(id=3, estimate_hours=8.0, created_at=RECENT))
    assert Mark.SIZE_OFF_GUIDE in marks(project(id=2, start_planned="2026-12-01", due="2026-12-30", created_at=RECENT))
    assert Mark.SIZE_OFF_GUIDE not in marks(project(id=2, start_planned="2026-12-01", due="2026-12-10", created_at=RECENT))
    assert Mark.SIZE_OFF_GUIDE in marks(goal(id=1, start_planned="2026-12-01", deadline="2026-12-05", created_at=RECENT))


def test_a_row_without_the_numbers_of_its_size_is_not_marked_for_it() -> None:
    assert Mark.SIZE_OFF_GUIDE not in marks(task(id=3, created_at=RECENT))
    assert Mark.SIZE_OFF_GUIDE not in marks(project(id=2, created_at=RECENT))


def test_a_waiting_row_that_names_its_condition_is_marked() -> None:
    waiting = task(id=3, state=State.WAITING, wait_condition="the reply comes", created_at=RECENT)
    assert Mark.WAIT_HAS_CONDITION in marks(waiting, last_changed=NOW)
    assert Mark.WAIT_HAS_CONDITION not in marks(waiting.with_changes(wait_condition=" "), last_changed=NOW)
    assert Mark.WAIT_HAS_CONDITION not in marks(waiting.with_changes(state=State.DOING), last_changed=NOW)


def test_a_wait_quiet_for_five_days_is_marked_and_four_is_not() -> None:
    waiting = task(id=3, state=State.WAITING, created_at=RECENT)
    assert Mark.WAIT_STALE in marks(waiting, last_changed=NOW - timedelta(days=5))
    assert Mark.WAIT_STALE not in marks(waiting, last_changed=NOW - timedelta(days=4, hours=23))


def test_a_someday_row_quiet_for_fourteen_days_is_marked() -> None:
    row = task(id=3, state=State.SOMEDAY, created_at=RECENT)
    assert Mark.SOMEDAY_STALE in marks(row, last_changed=NOW - timedelta(days=14))
    assert Mark.SOMEDAY_STALE not in marks(row, last_changed=NOW - timedelta(days=13))
    assert Mark.SOMEDAY_STALE not in marks(row.with_changes(state=State.WAITING), last_changed=NOW - timedelta(days=13))


def test_the_quiet_days_fall_back_to_the_time_the_row_was_written() -> None:
    old = (NOW - timedelta(days=9)).isoformat()
    assert Mark.WAIT_STALE in marks(task(id=3, state=State.WAITING, updated_at=old, created_at=RECENT))


def test_a_done_or_cancelled_row_has_no_mark() -> None:
    assert marks(task(id=3, state=State.DONE, due="2026-12-01", done_evidence="x")) == []
    assert marks(task(id=3, state=State.CANCELLED, due="2026-12-01", cancel_reason="r")) == []


def test_marks_are_only_returned_for_the_rows_that_have_one() -> None:
    rows = [task(id=3, due="2026-12-01", created_at=RECENT), task(id=4, created_at=RECENT)]
    assert all_marks(rows, TODAY, NOW) == {3: [Mark.DUE_PASSED]}


def test_the_review_is_five_marks_and_the_weaker_due_mark_and_the_other_marks_are_not_in_it() -> None:
    assert REVIEW_MARKS == {Mark.OVERDUE, Mark.DUE_PASSED, Mark.DATE_SOON, Mark.WAIT_HAS_CONDITION, Mark.WAIT_STALE,
                            Mark.SOMEDAY_STALE}
    assert Mark.LATE_START not in REVIEW_MARKS


def test_a_project_with_an_overdue_open_task_is_advised_at_risk() -> None:
    rows = [goal(id=1), project(id=2, parent_id=1), task(id=3, parent_id=2, due="2026-12-11")]
    assert advised_health(rows[1], rows, TODAY) is Health.AT_RISK
    assert advised_health(rows[0], rows, TODAY) is Health.AT_RISK


def test_no_advice_when_the_late_task_is_closed_or_not_late() -> None:
    closed = task(id=3, parent_id=2, due="2026-12-11", state=State.DONE, done_evidence="x")
    rows = [goal(id=1), project(id=2, parent_id=1), closed, task(id=4, parent_id=2, due="2026-12-20")]
    assert advised_health(rows[1], rows, TODAY) is None
    assert advised_health(rows[2], rows, TODAY) is None
