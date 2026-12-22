"""What each level must hold, where each level may sit, and what a provisional row may leave empty."""
from __future__ import annotations

import pytest

from backend.deck.rules.confirm_rules import confirm_problems
from backend.deck.rules.required_fields import entry_value_problems, given_owner_problems, given_parent_problems, item_problems, with_operator_owner
from backend.deck.vocabulary import Level, State
from backend.tests.deck.builders import ACTUALS, ESTIMATES, goal, milestone, operator_subtask, project, subtask, task


def test_a_complete_row_of_each_level_passes() -> None:
    assert item_problems(goal(), None) == []
    assert item_problems(project(), goal(id=1)) == []
    assert item_problems(task(), project(id=2)) == []
    assert item_problems(subtask(), task(id=3)) == []
    assert item_problems(operator_subtask(), task(id=3)) == []


def test_a_goal_without_its_achieved_state_is_refused() -> None:
    assert "missing_field:done_condition" in item_problems(goal(done_condition=None), None)


def test_a_theme_is_made_with_no_due_and_no_deadline_and_keeps_the_ones_it_holds() -> None:
    assert item_problems(goal(deadline=None, due=None, deadline_with=None), None) == []
    assert item_problems(goal(deadline=None), None) == []


def test_a_goal_with_a_deadline_must_have_a_due() -> None:
    assert "deadline_needs_due" in item_problems(goal(due=None), None)


@pytest.mark.parametrize("name", ["owner", "deliverable", "done_condition", "purpose"])
def test_a_project_without_a_required_field_is_refused(name: str) -> None:
    assert f"missing_field:{name}" in item_problems(project(**{name: "  "}), goal(id=1))


def test_a_project_sits_under_a_theme_or_a_milestone_or_under_none_if_it_is_an_old_row_and_never_under_another_level() -> None:
    assert item_problems(project(parent_id=None), None) == []
    assert item_problems(project(parent_id=4), milestone(id=4)) == []
    assert "parent_must_be:goal_or_milestone" in item_problems(project(), task(id=3))


def test_a_parent_that_is_named_and_not_there_is_not_found_not_a_wrong_level() -> None:
    assert item_problems(project(parent_id=7), None) == ["not_found:parent"]


@pytest.mark.parametrize("name", ["assignee", "done_condition"])
def test_a_task_without_a_required_field_is_refused(name: str) -> None:
    assert f"missing_field:{name}" in item_problems(task(**{name: None}), project(id=2))


@pytest.mark.parametrize("name", ["assignee", "done_condition"])
def test_a_subtask_without_a_required_field_is_refused(name: str) -> None:
    assert f"missing_field:{name}" in item_problems(subtask(**{name: None}), task(id=3))


def test_a_subtask_of_the_operator_needs_a_due_and_a_done_condition_and_no_recommendation_or_candidates() -> None:
    assert "missing_field:due" in item_problems(operator_subtask(due=None), task(id=3))
    assert "missing_field:done_condition" in item_problems(operator_subtask(done_condition=None), task(id=3))
    assert item_problems(operator_subtask(recommendation=None, candidates=()), task(id=3)) == []


def test_levels_must_sit_under_their_own_parent_level() -> None:
    assert item_problems(goal(parent_id=9), goal(id=9)) == []
    assert "parent_must_be:goal" in item_problems(goal(parent_id=9), project(id=9))
    assert item_problems(milestone(parent_id=9), goal(id=9)) == []
    assert "parent_must_be:goal" in item_problems(milestone(parent_id=9), project(id=9))
    assert "parent_must_be:project_or_goal_or_milestone" in item_problems(task(), task(id=3))
    assert "parent_must_be:task" in item_problems(subtask(), project(id=2))
    assert "parent_must_be:task" in item_problems(subtask(parent_id=None), None)


def test_a_task_is_given_a_project_or_a_theme_as_its_parent() -> None:
    assert given_parent_problems(task(), project(id=2)) == []
    assert given_parent_problems(task(parent_id=None), None) == ["missing_field:parent"]
    assert given_parent_problems(task(), goal(id=1)) == []
    assert given_parent_problems(task(), task(id=3)) == ["parent_must_be:project_or_goal_or_milestone"]
    assert given_parent_problems(task(), project(id=2)) == []


def test_the_other_levels_are_given_their_parent_as_item_problems_says() -> None:
    assert given_parent_problems(project(), goal(id=1)) == []
    assert given_parent_problems(project(parent_id=4), milestone(id=4)) == []
    assert given_parent_problems(project(parent_id=None), None) == ["missing_field:parent"]
    assert given_parent_problems(project(), task(id=3)) == ["parent_must_be:goal_or_milestone"]
    assert item_problems(project(parent_id=None), None) == []
    assert given_parent_problems(subtask(), task(id=3)) == []


def test_a_task_made_before_the_parent_was_required_stays_sound_under_a_goal_or_under_nothing() -> None:
    assert item_problems(task(), project(id=2)) == []
    assert item_problems(task(), goal(id=1)) == []
    assert item_problems(task(parent_id=None), None) == []
    assert item_problems(task(parent_id=7), None) == ["not_found:parent"]


def test_a_provisional_row_may_leave_the_required_fields_empty() -> None:
    bare = task(assignee=None, done_condition=None, state=State.PROVISIONAL)
    assert item_problems(bare, project(id=2)) == []
    assert item_problems(task(title="", state=State.PROVISIONAL), project(id=2)) == ["empty_title"]


def test_a_provisional_row_is_still_kept_to_its_place_and_dates() -> None:
    bare = task(state=State.PROVISIONAL, due="12/13")
    assert item_problems(bare, project(id=2)) == ["invalid_date:due"]
    assert "parent_must_be:task" in item_problems(subtask(state=State.PROVISIONAL, parent_id=None), None)


def test_a_done_task_needs_its_proof_and_a_done_subtask_does_not() -> None:
    assert "evidence_required" in item_problems(task(state=State.DONE, **ACTUALS), project(id=2))
    assert item_problems(task(state=State.DONE, done_evidence="commit 1", **ACTUALS), project(id=2)) == []
    assert item_problems(subtask(state=State.DONE, **ACTUALS), task(id=3)) == []


def test_a_cancelled_row_needs_its_reason() -> None:
    assert item_problems(task(state=State.CANCELLED), project(id=2)) == ["cancel_reason_required"]
    assert item_problems(task(state=State.CANCELLED, cancel_reason="not needed"), project(id=2)) == []


def test_a_row_put_away_for_someday_holds_no_date() -> None:
    assert "someday_has_no_dates" in item_problems(task(state=State.SOMEDAY, due="2026-12-20"), project(id=2))
    assert item_problems(task(state=State.SOMEDAY, due=None), project(id=2)) == []


def test_a_subtask_of_the_operator_put_away_for_someday_needs_no_due() -> None:
    assert item_problems(operator_subtask(state=State.SOMEDAY, due=None), task(id=3)) == []


def test_a_malformed_date_is_refused_and_a_real_one_passes() -> None:
    assert "invalid_date:due" in item_problems(task(due="2026-02-30"), project(id=2))
    assert "invalid_date:start_planned" in item_problems(task(start_planned="20261212"), project(id=2))
    assert item_problems(task(due="2026-12-30", start_planned="2026-12-01"), project(id=2)) == []


def test_fields_that_belong_to_other_levels_are_refused() -> None:
    assert "health_only_goal_or_project" in item_problems(task(health="late"), project(id=2))
    assert "goal_has_no_estimate" in item_problems(goal(estimate_hours=3.0), None)
    assert "counterpart_only_operator_subtask_or_task" in item_problems(subtask(counterpart_tab="tab-x"), task(id=3))
    assert "counterpart_only_operator_subtask_or_task" in item_problems(project(counterpart_tab="tab-x"), goal(id=1))
    assert "counterpart_only_operator_subtask_or_task" not in item_problems(task(counterpart_tab="tab-x"), project(id=2))


def test_a_negative_amount_is_refused() -> None:
    assert "negative_amount:actual_hours" in item_problems(task(actual_hours=-1.0), project(id=2))


def test_a_source_key_needs_both_its_name_and_its_id() -> None:
    assert "source_needs_name_and_id" in item_problems(task(source_name="list"), project(id=2))
    assert item_problems(task(source_name="list", source_id="7"), project(id=2)) == []


def test_the_standing_goal_needs_no_date() -> None:
    standing = goal(deadline=None, due=None, permanent_key="goal:daily")
    assert item_problems(standing, None) == []
    assert Level.GOAL is standing.level


@pytest.mark.parametrize("name", ESTIMATES)
def test_a_task_or_subtask_entering_doing_is_asked_for_its_estimates(name: str) -> None:
    left = {**ESTIMATES, name: None}
    assert entry_value_problems(task(state=State.DOING, **left)) == [f"missing_field:{name}"]
    assert entry_value_problems(subtask(state=State.DOING, **left)) == [f"missing_field:{name}"]


@pytest.mark.parametrize("name", ACTUALS)
def test_a_task_or_subtask_entering_done_is_asked_for_its_actuals(name: str) -> None:
    left = {**ACTUALS, name: None}
    assert entry_value_problems(subtask(state=State.DONE, **left)) == [f"missing_field:{name}"]
    assert entry_value_problems(task(state=State.DONE, done_evidence="x", **left)) == [f"missing_field:{name}"]


@pytest.mark.parametrize("state", [State.TODO, State.WAITING, State.SOMEDAY, State.PROVISIONAL, State.CANCELLED])
def test_the_values_are_asked_for_only_on_entering_doing_or_done(state: State) -> None:
    assert entry_value_problems(task(state=state)) == []


def test_a_row_that_stays_in_doing_or_done_is_not_asked_again_for_the_values_so_its_other_fields_may_be_mended() -> None:
    assert item_problems(task(state=State.DOING), project(id=2)) == []
    assert item_problems(subtask(state=State.DOING), task(id=3)) == []
    assert item_problems(task(state=State.DONE, done_evidence="x"), project(id=2)) == []


def test_a_standing_row_a_question_of_the_operator_a_project_and_a_goal_are_asked_for_no_values() -> None:
    assert entry_value_problems(task(state=State.DOING, permanent_key="task:waiting:alpha")) == []
    assert entry_value_problems(operator_subtask(state=State.DOING)) == []
    assert entry_value_problems(operator_subtask(state=State.DONE)) == []
    assert entry_value_problems(project(state=State.DOING)) == []
    assert entry_value_problems(goal(state=State.DOING)) == []


def test_a_theme_made_or_confirmed_with_no_owner_is_refused_and_an_old_theme_with_none_is_not_asked() -> None:
    assert given_owner_problems(goal(owner=None)) == ["missing_field:owner"]
    assert given_owner_problems(goal(owner="  ")) == ["missing_field:owner"]
    assert given_owner_problems(goal(owner="alpha")) == [] and given_owner_problems(goal(owner="operator")) == []
    assert given_owner_problems(project(owner=None)) == [] and given_owner_problems(goal(owner=None, permanent_key="goal:daily")) == []
    # a row that stays is asked nothing: not by the rules of its fields, not by the pass of the deploy that tells the rows that do not fit
    assert item_problems(goal(owner=None), None) == [] and confirm_problems(goal(owner=None, state=State.PROVISIONAL), None) == []


def test_a_theme_the_operator_makes_on_the_screen_with_no_owner_is_given_the_operator() -> None:
    assert with_operator_owner({"level": "goal", "title": "t"})["owner"] == "operator"
    assert with_operator_owner({"level": "goal", "title": "t", "owner": " "})["owner"] == "operator"
    assert with_operator_owner({"level": "goal", "title": "t", "owner": "agent_a:tiers/X"})["owner"] == "agent_a:tiers/X"
    assert "owner" not in with_operator_owner({"level": "project", "title": "t"})
