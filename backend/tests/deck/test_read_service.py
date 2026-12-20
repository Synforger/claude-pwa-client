"""Reading Deck: the one question of a tab (what is mine and not done), the one order, the marks, the review and the totals,
on the sample file."""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from backend.deck.rules.totals import Amounts
from backend.deck.service import item_service, link_service, read_service
from backend.deck.store import item_rows
from backend.deck.vocabulary import OPERATOR, Health, Level, Mark, State
from backend.tests.deck.builders import ESTIMATES, HUMAN, tab

TODAY = date(2026, 12, 12)
NOW = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)


def test_the_question_of_a_tab_is_its_rows_that_are_not_done_or_cancelled_in_the_one_order(sample) -> None:
    database, rows = sample
    mine = read_service.list_assigned(database, "deck", today=TODAY)
    assert [item.id for item in mine] == [rows.task_blocking, rows.subtask_own, rows.standing_waiting_task]
    assert all(item.state not in (State.DONE, State.CANCELLED) for item in mine)
    assert rows.task_done not in [item.id for item in mine] and rows.task_cancelled not in [item.id for item in mine]


def test_the_rows_of_the_operator_are_the_ones_to_answer_and_an_answered_one_is_not_among_them(sample) -> None:
    database, rows = sample
    waiting = [item.id for item in read_service.list_assigned(database, OPERATOR, today=TODAY)]
    assert set(waiting) == {rows.subtask_question, rows.decision_without_parent}
    assert rows.subtask_answered not in waiting


def test_a_tab_with_nothing_to_do_gets_an_empty_list(sample) -> None:
    database, _ = sample
    assert read_service.list_assigned(database, "nobody", today=TODAY) == []


def test_a_row_that_blocks_a_near_deadline_comes_first_in_the_whole_order_and_the_blocked_row_last(sample) -> None:
    database, rows = sample
    order = [item.id for item in read_service.ordered_items(database, today=TODAY)]
    assert order[0] == rows.task_blocking and order[-1] == rows.task_blocked
    assert rows.task_someday not in order and rows.task_done not in order and rows.task_cancelled not in order


def item_rows_below(database, item_id: int) -> list[int]:
    """The numbers of the open rows under a row (a task is not done while some stand below it)."""
    with database.reading() as connection:
        return [row.id for row in item_rows.open_rows_below(connection, item_id)]


def test_a_row_waits_no_more_once_everything_it_needed_is_done_or_cut(sample) -> None:
    database, rows = sample
    writer = tab("deck", "tab-deck")
    for below in item_rows_below(database, rows.task_blocking):
        item_service.move_state(database, HUMAN, below, State.CANCELLED, reason="settled before the task is done")
    item_service.record_actual(database, writer, rows.task_blocking, head_pct=3.0, children_pct=9.0, hours=7.0)
    item_service.move_state(database, writer, rows.task_blocking, State.DONE, evidence="merged https://example.test/proof")
    assert [item.id for item in read_service.ordered_items(database, today=TODAY)][-1] == rows.task_blocked
    outside = next(link for link in read_service.links_of(database, rows.task_blocked) if link.external_db)
    link_service.remove_link(database, writer, outside.id)
    assert [item.id for item in read_service.ordered_items(database, today=TODAY)][0] == rows.task_blocked


def test_the_marks_of_the_sample_are_the_ones_its_dates_make(sample) -> None:
    database, rows = sample
    marks = read_service.marks_of_all(database, today=TODAY, now=NOW)
    assert marks[rows.project_deck] == [Mark.LATE_START]
    assert Mark.DATE_SOON in marks[rows.task_blocking] and Mark.DATE_SOON in marks[rows.task_blocked]
    assert Mark.DEADLINE_SOON in marks[rows.task_blocked] and Mark.DEADLINE_SOON not in marks[rows.task_blocking]
    assert Mark.WAIT_HAS_CONDITION in marks[rows.task_waiting]
    assert Mark.SIZE_OFF_GUIDE in marks[rows.task_plain]
    assert rows.task_done not in marks and rows.task_cancelled not in marks


def test_the_days_a_row_has_been_quiet_are_counted_from_the_last_line_of_its_record(sample) -> None:
    database, rows = sample
    # The record of the sample ends on 2026-12-01.
    soon = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)
    quiet = read_service.marks_of_all(database, today=date(2026, 12, 5), now=soon)
    assert Mark.WAIT_STALE not in quiet[rows.task_waiting] and rows.task_someday not in quiet
    later = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
    assert Mark.WAIT_STALE in read_service.marks_of_all(database, today=date(2026, 12, 8), now=later)[rows.task_waiting]
    assert rows.task_someday not in read_service.marks_of_all(database, today=date(2026, 12, 8), now=later)
    far = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    assert Mark.SOMEDAY_STALE in read_service.marks_of_all(database, today=date(2026, 12, 20), now=far)[rows.task_someday]


def test_a_new_line_of_the_record_makes_the_quiet_days_start_again(sample) -> None:
    database, rows = sample
    item_service.update_item(database, tab("client-app", "tab-client"), rows.task_waiting, {"waiting_on": "someone else"})
    last = read_service.events_of(database, rows.task_waiting)[-1].at
    near = datetime.fromisoformat(last).replace(hour=23)
    assert Mark.WAIT_STALE not in read_service.marks_of_all(database, today=TODAY, now=near).get(rows.task_waiting, [])


def test_the_review_shows_only_rows_that_are_not_done_with_a_mark_of_the_review(sample) -> None:
    database, rows = sample
    reviewed = {item.id: marks for item, marks in read_service.review(database, today=TODAY, now=NOW)}
    assert reviewed[rows.task_waiting] == [Mark.WAIT_HAS_CONDITION, Mark.WAIT_STALE]
    assert reviewed[rows.task_blocking] == [Mark.DATE_SOON]
    assert rows.project_deck not in reviewed and rows.task_plain not in reviewed
    assert rows.task_done not in reviewed and rows.task_cancelled not in reviewed
    assert all(mark in {Mark.OVERDUE, Mark.DUE_PASSED, Mark.DEADLINE_SOON, Mark.DATE_SOON, Mark.WAIT_HAS_CONDITION, Mark.WAIT_STALE,
                        Mark.SOMEDAY_STALE}
               for marks in reviewed.values() for mark in marks)


def test_a_goal_and_a_project_with_a_late_open_task_are_advised_at_risk_until_the_owner_says_so(sample) -> None:
    database, rows = sample
    item_service.update_item(database, tab("deck", "tab-deck"), rows.task_blocking, {"due": "2026-12-10"})
    advice = read_service.health_advice(database, today=TODAY)
    assert advice == {rows.goal: Health.AT_RISK, rows.project_deck: Health.AT_RISK}
    item_service.update_item(database, tab("deck", "tab-deck"), rows.project_deck, {"health": "at_risk"})
    assert read_service.health_advice(database, today=TODAY) == {rows.goal: Health.AT_RISK}


def test_a_goal_and_a_project_name_the_late_open_tasks_under_them_and_a_task_names_none(sample) -> None:
    database, rows = sample
    assert read_service.late_task_titles(database, today=TODAY) == {}
    item_service.update_item(database, tab("deck", "tab-deck"), rows.task_blocking, {"due": "2026-12-10"})
    title = read_service.get_item(database, rows.task_blocking).title
    assert read_service.late_task_titles(database, today=TODAY) == {rows.goal: [title], rows.project_deck: [title]}


def test_a_subtask_counts_the_child_tabs_that_took_it_up_and_are_working_now_and_a_cancelled_one_counts_none(sample) -> None:
    database, rows = sample
    writer = tab("deck", "tab-deck")
    item_service.update_item(database, writer, rows.subtask_own, dict(ESTIMATES))
    for session_id in ("child-1", "child-2", "tier-tab"):
        item_service.start_item(database, writer, rows.subtask_own, session_id)
    is_working_child = lambda session_id: session_id == "child-1"  # noqa: E731
    assert read_service.working_children_of_subtasks(database, is_working_child) == {rows.subtask_own: 1}
    assert read_service.working_children_of_subtasks(database, lambda session_id: False) == {}
    item_service.move_state(database, writer, rows.subtask_own, "cancelled", reason="not needed")
    assert read_service.working_children_of_subtasks(database, lambda session_id: True) == {}


def test_totals_add_the_leaves_under_a_row(sample) -> None:
    database, rows = sample
    assert read_service.totals_under(database, rows.task_done).actual == Amounts(0.05, 0.1, 3.5)
    estimate = read_service.totals_under(database, rows.project_deck).estimate
    assert (estimate.head_pct, estimate.children_pct, estimate.hours) == pytest.approx((0.14 + 0.04, 0.35 + 0.07, 8.0 + 4.0))
    assert read_service.totals_under(database, rows.goal).actual == Amounts(0.05, 0.1, 3.5)


def test_the_children_of_a_row_come_in_their_position_and_the_goals_under_none(sample) -> None:
    database, rows = sample
    assert [item.id for item in read_service.list_children(database, rows.project_deck)][:3] == [
        rows.task_done, rows.task_blocking, rows.task_blocked]
    assert [item.level for item in read_service.list_children(database, None)] == [Level.GOAL, Level.GOAL]


def test_a_row_that_is_not_there_is_none_and_the_record_of_the_whole_file_is_in_order(sample) -> None:
    database, rows = sample
    assert read_service.get_item(database, 999) is None
    ids = [event.id for event in read_service.events_of(database)]
    assert ids == sorted(ids) and len(ids) == len(set(ids))
    assert read_service.get_item(database, rows.task_blocking).level is Level.TASK
