"""The sums of estimates and actuals: only the leaves are added."""
from __future__ import annotations

from backend.deck.rules.totals import Amounts, totals_of
from backend.tests.deck.builders import goal, project, subtask, task


def test_a_leaf_task_gives_its_own_numbers() -> None:
    rows = [task(id=3, estimate_head_usd=1.0, estimate_children_usd=2.0, estimate_hours=3.0)]
    assert totals_of(3, rows).estimate == Amounts(1.0, 2.0, 3.0)


def test_a_task_with_valued_subtasks_counts_as_its_subtasks_and_not_twice() -> None:
    rows = [task(id=3, estimate_hours=10.0), subtask(id=4, parent_id=3, estimate_hours=2.0), subtask(id=5, parent_id=3, estimate_hours=3.0)]
    assert totals_of(3, rows).estimate == Amounts(0.0, 0.0, 5.0)


def test_a_task_whose_subtasks_hold_no_value_counts_by_its_own_value() -> None:
    rows = [task(id=3, estimate_hours=10.0), subtask(id=4, parent_id=3)]
    assert totals_of(3, rows).estimate == Amounts(0.0, 0.0, 10.0)


def test_a_project_adds_its_leaves_across_levels() -> None:
    rows = [
        project(id=2), task(id=3, parent_id=2, estimate_hours=4.0, estimate_head_usd=1.0),
        task(id=4, parent_id=2, estimate_hours=9.0), subtask(id=5, parent_id=4, estimate_hours=1.0, estimate_children_usd=2.0),
    ]
    assert totals_of(2, rows).estimate == Amounts(1.0, 2.0, 5.0)


def test_a_goal_holds_no_value_of_its_own_and_adds_its_projects() -> None:
    rows = [goal(id=1), project(id=2, parent_id=1, estimate_hours=7.0), project(id=6, parent_id=1, estimate_hours=2.0)]
    assert totals_of(1, rows).estimate == Amounts(0.0, 0.0, 9.0)


def test_the_estimate_and_the_actual_are_summed_apart() -> None:
    rows = [task(id=3, estimate_hours=4.0, actual_hours=5.0, actual_head_usd=2.0), task(id=4, parent_id=2, estimate_hours=1.0)]
    result = totals_of(3, rows)
    assert result.estimate == Amounts(0.0, 0.0, 4.0)
    assert result.actual == Amounts(2.0, 0.0, 5.0)


def test_nothing_estimated_or_done_gives_none() -> None:
    rows = [project(id=2), task(id=3, parent_id=2)]
    assert totals_of(2, rows).estimate is None
    assert totals_of(2, rows).actual is None
