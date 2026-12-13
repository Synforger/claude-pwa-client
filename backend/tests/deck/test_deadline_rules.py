"""Who may put, change or remove a deadline and what a deadline must carry: a tab puts one on a row that has none and names whom
it was promised to, only a human moves or removes one that is there, and a row already holding one with nobody named is left
alone by a write that does not touch it. A task or subtask under a row that holds a deadline or a due day holds a due day, and
none after that deadline, asked of a row being made and of a write that touches a date."""
from __future__ import annotations

import pytest

from backend.deck.rules.deadline_rules import deadline_problems, parent_date_problems
from backend.deck.rules.edit_rules import edit_problems
from backend.deck.vocabulary import State
from backend.tests.deck.builders import HUMAN, goal, project, subtask, tab, task

TAB = tab("alpha")
PLACED = task(deadline="2026-12-20", deadline_with="the client", due="2026-12-19")
NONE = task()
LEGACY = task(deadline="2026-12-20", due="2026-12-19")


@pytest.mark.parametrize("writer", [TAB, HUMAN], ids=["tab", "human"])
def test_a_deadline_put_with_its_party_is_allowed_to_a_tab_and_to_a_human(writer) -> None:
    assert deadline_problems(NONE, PLACED, writer) == []
    assert deadline_problems(None, PLACED, writer) == []


@pytest.mark.parametrize("writer", [TAB, HUMAN], ids=["tab", "human"])
def test_a_deadline_put_with_nobody_named_is_refused_whoever_writes(writer) -> None:
    unnamed = PLACED.with_changes(deadline_with=None)
    assert deadline_problems(NONE, unnamed, writer) == ["deadline_with_required"]
    assert deadline_problems(None, unnamed, writer) == ["deadline_with_required"]
    assert deadline_problems(NONE, PLACED.with_changes(deadline_with="  "), writer) == ["deadline_with_required"]


def test_a_tab_cannot_change_or_remove_a_deadline_that_is_there() -> None:
    assert deadline_problems(PLACED, PLACED.with_changes(deadline="2026-12-25"), TAB) == ["deadline_fixed"]
    assert deadline_problems(PLACED, PLACED.with_changes(deadline=None), TAB) == ["deadline_fixed"]
    assert deadline_problems(PLACED, PLACED.with_changes(deadline="2026-12-25", deadline_with=None), TAB) == [
        "deadline_fixed", "deadline_with_required"]


def test_a_human_changes_or_removes_a_deadline_and_keeps_its_party() -> None:
    assert deadline_problems(PLACED, PLACED.with_changes(deadline="2026-12-25"), HUMAN) == []
    assert deadline_problems(PLACED, PLACED.with_changes(deadline=None), HUMAN) == []
    assert deadline_problems(PLACED, PLACED.with_changes(deadline="2026-12-25", deadline_with=None), HUMAN) == [
        "deadline_with_required"]


def test_a_write_that_leaves_the_deadline_alone_is_not_asked_even_on_a_row_with_nobody_named() -> None:
    assert deadline_problems(LEGACY, LEGACY.with_changes(title="new title"), TAB) == []
    assert deadline_problems(LEGACY, LEGACY.with_changes(due="2026-12-18"), TAB) == []
    assert deadline_problems(NONE, NONE.with_changes(due="2026-12-18"), TAB) == []
    assert deadline_problems(PLACED, PLACED.with_changes(deadline_with="someone else"), TAB) == []


def test_a_row_with_nobody_named_is_refused_when_its_deadline_is_touched() -> None:
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline="2026-12-22"), HUMAN) == ["deadline_with_required"]
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline="2026-12-22"), TAB) == ["deadline_fixed", "deadline_with_required"]
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline=None), TAB) == ["deadline_fixed"]
    assert deadline_problems(LEGACY, LEGACY.with_changes(deadline=None), HUMAN) == []


def test_the_rule_is_part_of_the_judgement_of_a_field_change() -> None:
    parent = [project(id=2)]
    assert edit_problems(PLACED, PLACED.with_changes(deadline="2026-12-25"), parent, TAB) == ["deadline_fixed"]
    assert edit_problems(NONE, PLACED.with_changes(deadline_with=None), parent, TAB) == ["deadline_with_required"]
    assert edit_problems(NONE, PLACED, parent, TAB) == []
    assert edit_problems(LEGACY, LEGACY.with_changes(title="x"), parent, TAB) == []


GOAL_DEADLINE = goal(id=1, deadline="2026-12-20", deadline_with="the client")
DEADLINE_PARENT = project(id=2, deadline="2026-12-18", deadline_with="the client")
DUE_PARENT = project(id=2, due="2026-12-18")
BARE_PARENT = project(id=2)


@pytest.mark.parametrize("parent", [DEADLINE_PARENT, DUE_PARENT], ids=["deadline", "due"])
def test_a_task_made_under_a_dated_row_needs_a_due_day(parent) -> None:
    assert parent_date_problems(None, task(due=None), [parent]) == ["missing_field:due"]
    assert parent_date_problems(None, subtask(due=None), [task(id=3, due="2026-12-18"), parent]) == ["missing_field:due"]
    assert parent_date_problems(None, task(due="2026-12-10"), [parent]) == []


def test_a_row_under_rows_with_no_date_is_not_asked_for_one() -> None:
    assert parent_date_problems(None, task(due=None), [BARE_PARENT, goal(id=1, deadline=None, due=None)]) == []
    assert parent_date_problems(None, task(due=None), []) == []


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


def test_only_a_task_or_a_subtask_that_asks_for_fields_is_asked_for_a_due_day() -> None:
    above = [DEADLINE_PARENT]
    assert parent_date_problems(None, project(deadline="2026-12-30"), above) == []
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
    assert edit_problems(dated, dated.with_changes(title="x"), [DEADLINE_PARENT], TAB) == []
