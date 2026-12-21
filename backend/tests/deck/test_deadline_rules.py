"""Who may put, change or remove a deadline and what a deadline must carry: a tab puts, moves or removes one only on the operator's
word (`needs_approval:deadline`) and names whom it was promised to, the operator does as they like, and a row already holding one
with nobody named is left alone by a write that does not touch it. A task or subtask under a row that holds a deadline or a due
day holds a due day, and none after that deadline, asked of a row being made and of a write that touches a date."""
from __future__ import annotations

import pytest

from backend.deck.rules.deadline_rules import deadline_problems, parent_date_problems
from backend.deck.rules.edit_rules import edit_problems
from backend.deck.vocabulary import State
from backend.tests.deck.builders import HUMAN, goal, milestone, project, subtask, tab, task

TAB = tab("alpha")
TAB_ON_WORD = TAB.with_operator_said("move the deadline to the 25th")
PLACED = task(deadline="2026-12-20", deadline_with="the client", due="2026-12-19")
NONE = task()
LEGACY = task(deadline="2026-12-20", due="2026-12-19")
APPROVAL = ["needs_approval:deadline"]


@pytest.mark.parametrize("writer", [TAB_ON_WORD, HUMAN], ids=["tab-on-the-operators-word", "human"])
def test_a_deadline_put_with_its_party_is_allowed_to_the_operator_and_to_a_tab_on_their_word(writer) -> None:
    assert deadline_problems(NONE, PLACED, writer) == []
    assert deadline_problems(None, PLACED, writer) == []


def test_a_tab_puts_moves_and_removes_a_deadline_only_on_the_operators_word() -> None:
    assert deadline_problems(NONE, PLACED, TAB) == APPROVAL
    assert deadline_problems(None, PLACED, TAB) == APPROVAL
    assert deadline_problems(PLACED, PLACED.with_changes(deadline="2026-12-25"), TAB) == APPROVAL
    assert deadline_problems(PLACED, PLACED.with_changes(deadline=None), TAB) == APPROVAL
    assert deadline_problems(PLACED, PLACED.with_changes(deadline="2026-12-25"), TAB_ON_WORD) == []
    assert deadline_problems(PLACED, PLACED.with_changes(deadline=None), TAB_ON_WORD) == []


def test_a_deadline_on_a_proposal_that_is_still_provisional_is_not_asked() -> None:
    proposal = PLACED.with_changes(state=State.PROVISIONAL)
    assert deadline_problems(None, proposal, TAB) == []
    assert deadline_problems(NONE.with_changes(state=State.PROVISIONAL), proposal, TAB) == []
    assert deadline_problems(NONE, proposal, TAB) == APPROVAL


@pytest.mark.parametrize("writer", [TAB_ON_WORD, HUMAN], ids=["tab-on-the-operators-word", "human"])
def test_a_deadline_put_with_nobody_named_is_refused_whoever_writes(writer) -> None:
    unnamed = PLACED.with_changes(deadline_with=None)
    assert deadline_problems(NONE, unnamed, writer) == ["deadline_with_required"]
    assert deadline_problems(None, unnamed, writer) == ["deadline_with_required"]
    assert deadline_problems(NONE, PLACED.with_changes(deadline_with="  "), writer) == ["deadline_with_required"]


def test_a_write_that_leaves_the_deadline_alone_is_not_asked_even_on_a_row_with_nobody_named() -> None:
    assert deadline_problems(LEGACY, LEGACY.with_changes(title="new title"), TAB) == []
    assert deadline_problems(LEGACY, LEGACY.with_changes(due="2026-12-18"), TAB) == []
    assert deadline_problems(NONE, NONE.with_changes(due="2026-12-18"), TAB) == []
    assert deadline_problems(PLACED, PLACED.with_changes(deadline_with="someone else"), TAB) == []


def test_a_row_with_nobody_named_is_refused_when_its_deadline_is_touched() -> None:
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline="2026-12-22"), HUMAN) == ["deadline_with_required"]
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline="2026-12-22"), TAB) == APPROVAL + ["deadline_with_required"]
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline=None), TAB) == APPROVAL
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline=None), HUMAN) == []


def test_the_rule_is_part_of_the_judgement_of_a_field_change() -> None:
    parent = [project(id=2)]
    assert edit_problems(PLACED, PLACED.with_changes(deadline="2026-12-25"), parent, TAB) == APPROVAL
    assert edit_problems(NONE, PLACED.with_changes(deadline_with=None), parent, TAB_ON_WORD) == ["deadline_with_required"]
    assert edit_problems(NONE, PLACED, parent, TAB_ON_WORD) == []
    assert edit_problems(LEGACY, LEGACY.with_changes(due="2026-12-18"), parent, TAB) == []


GOAL_DEADLINE = goal(id=1, deadline="2026-12-20", deadline_with="the client")
DEADLINE_PARENT = project(id=2, deadline="2026-12-18", deadline_with="the client")
DUE_PARENT = project(id=2, due="2026-12-18")
BARE_PARENT = project(id=2, start_planned=None, due=None)


@pytest.mark.parametrize("parent", [DEADLINE_PARENT, DUE_PARENT], ids=["deadline", "due"])
def test_a_task_made_under_a_dated_row_needs_a_due_day(parent) -> None:
    assert parent_date_problems(None, task(due=None), [parent]) == ["missing_field:due"]
    assert parent_date_problems(None, subtask(due=None), [task(id=3, due="2026-12-18"), parent]) == ["missing_field:due"]
    assert parent_date_problems(None, task(due="2026-12-10"), [parent]) == []


def test_a_row_under_rows_with_no_date_and_no_theme_is_not_asked_for_one() -> None:
    assert parent_date_problems(None, task(due=None), [BARE_PARENT]) == []
    assert parent_date_problems(None, task(due=None), []) == []


def test_a_row_under_a_theme_is_asked_for_a_due_day_even_when_nothing_above_holds_a_date() -> None:
    bare_theme = goal(id=1, deadline=None, due=None)
    assert parent_date_problems(None, task(due=None, start_planned=None), [BARE_PARENT, bare_theme]) == ["missing_field:due"]
    assert parent_date_problems(None, task(due=None, start_planned=None), [bare_theme]) == ["missing_field:due"]
    assert parent_date_problems(None, subtask(due=None, start_planned=None), [task(id=3, due=None, start_planned=None), BARE_PARENT, bare_theme]) == ["missing_field:due"]
    assert parent_date_problems(None, project(due=None, start_planned=None), [bare_theme]) == ["missing_field:due"]
    assert parent_date_problems(None, task(due="2026-12-10", start_planned=None), [BARE_PARENT, bare_theme]) == []


def test_the_start_is_still_asked_only_when_a_row_above_holds_a_date() -> None:
    assert parent_date_problems(None, task(due=None, start_planned=None), [BARE_PARENT, GOAL_DEADLINE]) == ["missing_field:due", "missing_field:start_planned"]
    assert parent_date_problems(None, task(due="2026-12-10", start_planned=None), [BARE_PARENT, goal(id=1, deadline=None, due=None)]) == []


def test_a_theme_does_not_ask_the_rows_a_standing_row_a_someday_row_a_theme_or_a_milestone_for_a_due_day() -> None:
    bare_theme = goal(id=1, deadline=None, due=None)
    assert parent_date_problems(None, task(due=None, permanent_key="waiting"), [bare_theme]) == []
    assert parent_date_problems(None, task(due=None, state=State.SOMEDAY), [bare_theme]) == []
    assert parent_date_problems(None, goal(due=None, parent_id=1), [bare_theme]) == []
    assert parent_date_problems(None, milestone(due=None, parent_id=1), [bare_theme]) == []
    assert parent_date_problems(None, task(due=None), [project(id=2, permanent_key="tab", start_planned=None, due=None), goal(id=1, deadline=None, due=None, permanent_key="daily")]) == []


def test_a_milestone_a_project_sits_under_is_no_span_above_it() -> None:
    above = [milestone(id=4, start_planned="2026-12-10", due="2026-12-15", deadline="2026-12-16", deadline_with="the client")]
    assert parent_date_problems(None, project(due=None, start_planned=None, parent_id=4), above) == []
    assert parent_date_problems(None, project(due="2026-12-30", start_planned="2026-12-01", parent_id=4), above) == []


def test_a_task_under_an_undated_project_of_a_goal_with_a_deadline_needs_a_due_day() -> None:
    above = [BARE_PARENT, GOAL_DEADLINE]
    assert parent_date_problems(None, task(due=None), above) == ["missing_field:due"]
    assert parent_date_problems(None, subtask(due=None), [task(id=3, due=None), *above]) == ["missing_field:due"]
    assert parent_date_problems(None, task(due="2026-12-10"), above) == []


def test_a_due_day_after_the_deadline_of_a_goal_two_levels_up_is_refused() -> None:
    above = [BARE_PARENT, GOAL_DEADLINE]
    assert parent_date_problems(None, task(due="2026-12-21"), above) == ["due_after_parent_deadline"]
    assert parent_date_problems(None, task(due="2026-12-20"), above) == []


def test_a_due_day_is_held_to_the_earliest_deadline_above_it() -> None:
    assert parent_date_problems(None, task(due="2026-12-19"), [DEADLINE_PARENT, GOAL_DEADLINE]) == ["due_after_parent_deadline"]
    assert parent_date_problems(None, task(due="2026-12-18"), [DEADLINE_PARENT, GOAL_DEADLINE]) == []
    assert parent_date_problems(None, task(due="2026-12-19"), [BARE_PARENT, GOAL_DEADLINE]) == []


def test_a_due_day_after_a_due_day_above_is_not_refused() -> None:
    assert parent_date_problems(None, task(due="2026-12-19"), [DUE_PARENT]) == []


def test_only_a_row_that_asks_for_fields_is_asked_for_a_due_day_and_a_goal_is_not_asked() -> None:
    above = [DEADLINE_PARENT]
    assert parent_date_problems(None, goal(deadline="2026-12-30"), above) == []
    assert parent_date_problems(None, project(start_planned=None, due=None), above) == ["missing_field:due", "missing_field:start_planned"]
    assert parent_date_problems(None, task(state=State.PROVISIONAL, due=None), above) == []
    assert parent_date_problems(None, task(state=State.SOMEDAY, due=None), above) == []
    assert parent_date_problems(None, task(permanent_key="errands", due=None), above) == []


def test_a_row_that_is_there_is_asked_only_by_a_write_that_touches_a_date() -> None:
    above = [DEADLINE_PARENT]
    old = task(due=None)
    assert parent_date_problems(old, old.with_changes(title="new title"), above) == []
    assert parent_date_problems(old, old.with_changes(due="2026-12-25"), above) == ["due_after_parent_deadline"]
    dated = task(due="2026-12-10")
    assert parent_date_problems(dated, dated.with_changes(due=None), above) == ["missing_field:due"]
    assert parent_date_problems(dated, dated.with_changes(due="2026-12-11"), above) == []


def test_the_rule_of_the_rows_above_is_part_of_the_judgement_of_a_field_change() -> None:
    dated = task(due="2026-12-10")
    assert edit_problems(dated, dated.with_changes(due="2026-12-25"), [DEADLINE_PARENT], TAB) == ["due_after_parent_deadline"]
    assert edit_problems(dated, dated.with_changes(due="2026-12-25"), [BARE_PARENT, GOAL_DEADLINE], TAB) == ["due_after_parent_deadline"]
    assert edit_problems(dated, dated.with_changes(next_step="x"), [DEADLINE_PARENT], TAB) == []


SPAN_PARENT = project(id=2, start_planned="2026-12-10", due="2026-12-20", deadline="2026-12-22", deadline_with="the client")


def test_a_row_under_a_row_with_a_start_needs_a_start_and_a_due_day_and_a_request_of_the_operator_needs_no_start() -> None:
    started = project(id=2, start_planned="2026-12-10", due=None)
    assert parent_date_problems(None, task(start_planned=None, due=None), [started]) == ["missing_field:due", "missing_field:start_planned"]
    assert parent_date_problems(None, task(start_planned="2026-12-11", due="2026-12-12"), [started]) == []
    asked = subtask(assignee="operator", start_planned=None, due="2026-12-12")
    assert parent_date_problems(None, asked, [task(id=3, start_planned="2026-12-11"), started]) == []


def test_a_project_under_a_goal_with_a_date_is_asked_for_a_start_and_a_due_day_too() -> None:
    above = [goal(id=1, deadline="2026-12-31", due="2026-12-28")]
    assert parent_date_problems(None, project(start_planned=None, due=None), above) == ["missing_field:due", "missing_field:start_planned"]
    assert parent_date_problems(None, project(start_planned="2026-12-01", due="2026-12-25"), above) == []
    assert parent_date_problems(None, project(start_planned=None, due=None, state=State.PROVISIONAL), above) == []


def test_a_start_and_a_due_day_stay_inside_the_span_above() -> None:
    above = [SPAN_PARENT]
    assert parent_date_problems(None, task(start_planned="2026-12-09", due="2026-12-15"), above) == ["start_before_parent_start"]
    assert parent_date_problems(None, task(start_planned="2026-12-23", due="2026-12-23"), above) == [
        "start_after_parent_deadline", "due_after_parent_deadline"]
    assert parent_date_problems(None, task(start_planned="2026-12-11", due="2026-12-09"), above) == ["due_before_parent_start"]
    assert parent_date_problems(None, task(start_planned="2026-12-10", due="2026-12-22"), above) == []


def test_the_latest_start_and_the_earliest_deadline_above_decide() -> None:
    above = [SPAN_PARENT, goal(id=1, start_planned="2026-12-12", deadline="2026-12-21")]
    assert parent_date_problems(None, task(start_planned="2026-12-11", due="2026-12-15"), above) == ["start_before_parent_start"]
    assert parent_date_problems(None, task(start_planned="2026-12-12", due="2026-12-21"), above) == []


def test_a_write_that_touches_the_start_is_asked_and_one_that_touches_nothing_of_the_span_is_not() -> None:
    above = [SPAN_PARENT]
    old = task(start_planned="2026-12-01", due="2026-12-15")
    assert parent_date_problems(old, old.with_changes(title="new title"), above) == []
    assert parent_date_problems(old, old.with_changes(start_planned="2026-12-02"), above) == ["start_before_parent_start"]
