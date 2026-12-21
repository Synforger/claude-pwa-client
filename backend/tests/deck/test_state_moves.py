"""Which state a row may move to and who may move it."""
from __future__ import annotations

import pytest

from backend.deck.rules.state_moves import ALLOWED_MOVES, move_problems
from backend.deck.vocabulary import State, WriterKind
from backend.deck.writer import Writer
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, goal, milestone, operator_subtask, project, subtask, tab, task

PROJECT = project(id=2)
TASK = task(id=3)


def move(before, to: State, writer, parent=PROJECT, **changes):
    return move_problems(before, before.with_changes(state=to, **changes), parent, writer)


def test_every_state_has_a_row_in_the_table_of_moves() -> None:
    assert set(ALLOWED_MOVES) == set(State)


def test_the_normal_run_of_a_task_is_allowed_to_its_assignee() -> None:
    owner = tab("alpha")
    assert move(task(**ESTIMATES), State.DOING, owner) == []
    assert move(task(state=State.DOING), State.WAITING, owner) == []
    assert move(task(state=State.WAITING, **ESTIMATES), State.DOING, owner) == []
    assert move(task(state=State.DOING, **ACTUALS), State.DONE, owner, done_evidence="commit") == []


def test_a_move_to_the_state_it_is_in_or_not_in_the_table_is_refused() -> None:
    assert move(task(), State.TODO, HUMAN) == ["already_in_state"]
    assert move(task(state=State.DONE, done_evidence="x"), State.WAITING, HUMAN) == ["move_not_allowed:done>waiting"]
    assert move(task(), State.PROVISIONAL, HUMAN) == ["move_not_allowed:todo>provisional"]


def test_a_task_is_not_done_without_its_proof() -> None:
    assert move(task(state=State.DOING, **ACTUALS), State.DONE, tab("alpha")) == ["evidence_required"]


@pytest.mark.parametrize("writer", [tab("alpha"), HUMAN], ids=["tab", "human"])
def test_a_row_that_still_names_whom_it_waits_on_is_not_done(writer) -> None:
    waiting = task(state=State.WAITING, waiting_on="the operator's unlock", **ACTUALS)
    assert move(waiting, State.DONE, writer, done_evidence="x") == ["waiting_on_left"]
    sub = subtask(state=State.WAITING, waiting_on="the client", **ACTUALS)
    assert move(sub, State.DONE, writer, parent=TASK) == ["waiting_on_left"]


def test_a_row_whose_wait_is_emptied_is_done_and_the_wait_only_blocks_the_move_to_done() -> None:
    owner = tab("alpha")
    for emptied in (None, "", "  "):
        row = task(state=State.WAITING, waiting_on=emptied, **ACTUALS)
        assert move(row, State.DONE, owner, done_evidence="x") == []
    waiting = task(state=State.WAITING, waiting_on="the client", **ESTIMATES)
    assert move(waiting, State.DOING, owner) == []
    assert move(waiting, State.CANCELLED, owner, cancel_reason="no longer needed") == []


def test_the_wait_is_judged_after_the_permission_of_the_move() -> None:
    waiting = task(state=State.WAITING, waiting_on="the client", **ACTUALS)
    assert move(waiting, State.DONE, tab("beta"), done_evidence="x") == ["not_the_closer:task"]


def test_only_the_assignee_closes_a_task() -> None:
    row = task(state=State.DOING, **ACTUALS)
    assert move(row, State.DONE, tab("beta"), done_evidence="x") == ["not_the_closer:task"]
    assert move(row, State.DONE, Writer(WriterKind.TAB, "tab-x"), done_evidence="x") == ["not_the_closer:task"]
    assert move(row, State.DONE, HUMAN, done_evidence="x") == []


def test_only_the_owner_closes_a_project() -> None:
    parent = goal(id=1)
    assert move(project(state=State.DOING), State.DONE, tab("alpha"), parent=parent) == []
    assert move(project(state=State.DOING), State.DONE, tab("beta"), parent=parent) == ["not_the_closer:project"]


def test_only_the_operator_closes_or_cancels_a_goal() -> None:
    assert move(goal(), State.DONE, tab("alpha"), parent=None) == ["operator_only:goal"]
    assert move(goal(), State.CANCELLED, tab("alpha"), parent=None, cancel_reason="r") == ["operator_only:goal"]
    assert move(goal(), State.DOING, tab("alpha"), parent=None) == ["operator_only:goal"]
    assert move(goal(), State.DONE, HUMAN, parent=None) == []
    assert move(goal(), State.DONE, tab("alpha").with_operator_said("close it"), parent=None) == ["operator_only:goal"]


def test_only_the_operator_closes_a_milestone_and_a_tab_still_cancels_a_provisional_one() -> None:
    assert move(milestone(), State.DONE, tab("alpha"), parent=None) == ["operator_only:milestone"]
    assert move(milestone(), State.CANCELLED, tab("alpha"), parent=None, cancel_reason="r") == ["operator_only:milestone"]
    assert move(milestone(), State.DOING, tab("alpha"), parent=None) == []
    assert move(milestone(state=State.PROVISIONAL), State.CANCELLED, tab("alpha"), parent=None, cancel_reason="r") == []
    assert move(milestone(state=State.PROVISIONAL), State.DONE, tab("alpha"), parent=None) == ["operator_only:milestone"]
    assert move(milestone(), State.DONE, HUMAN, parent=None) == []


def test_a_row_that_needs_a_human_answer_is_done_only_by_a_human_write() -> None:
    row = operator_subtask(needs_human=True)
    assert move(row, State.DONE, tab("alpha", "tab-alpha"), parent=TASK) == ["human_answer_required"]
    assert move(row, State.DONE, tab("alpha", "tab-alpha").with_operator_said("tidy the notes"), parent=TASK) == ["human_answer_required"]
    assert move(row, State.DONE, tab("alpha", "tab-alpha").with_operator_said("pay it", quoted=True), parent=TASK) == []
    assert move(row, State.DONE, tab("alpha", "tab-alpha").with_operator_said("  ", quoted=True), parent=TASK) == ["human_answer_required"]
    assert move(row, State.DONE, HUMAN, parent=TASK) == []


def test_the_tab_that_holds_a_question_closes_it_when_no_human_answer_is_needed() -> None:
    row = operator_subtask()
    assert move(row, State.DONE, tab("alpha", "tab-alpha"), parent=TASK) == []
    assert move(row, State.DONE, tab("alpha", "tab-other"), parent=TASK) == ["not_the_closer:subtask"]


def test_a_subtask_is_closed_by_its_assignee() -> None:
    assert move(subtask(**ACTUALS), State.DONE, tab("alpha"), parent=TASK) == []
    assert move(subtask(**ACTUALS), State.DONE, tab("beta"), parent=TASK) == ["not_the_closer:subtask"]


def test_a_provisional_row_leaves_only_by_the_operators_hand() -> None:
    row = task(state=State.PROVISIONAL)
    assert move(row, State.TODO, tab("alpha")) == ["operator_only:confirm_provisional"]
    assert move(row, State.TODO, HUMAN) == []


def test_a_provisional_row_is_also_confirmed_by_a_tab_that_carries_the_operators_words() -> None:
    row = task(state=State.PROVISIONAL)
    assert move(row, State.TODO, tab("alpha").with_operator_said("go with the recommendations")) == []
    assert move(row, State.TODO, tab("alpha").with_operator_said("  ")) == ["operator_only:confirm_provisional"]


def test_a_provisional_row_may_be_closed_without_the_operators_hand() -> None:
    row = task(state=State.PROVISIONAL, **ACTUALS)
    assert move(row, State.DONE, tab("alpha"), done_evidence="commit") == []
    assert move(row, State.DONE, tab("alpha")) == ["evidence_required"]
    assert move(row, State.TODO, tab("alpha")) == ["operator_only:confirm_provisional"]


def test_a_provisional_row_cannot_be_confirmed_while_its_fields_are_empty() -> None:
    row = task(state=State.PROVISIONAL, assignee=None, done_condition=None)
    assert move(row, State.TODO, HUMAN) == ["missing_field:assignee", "missing_field:done_condition"]


def test_a_tab_may_cancel_its_own_provisional_row_with_a_reason() -> None:
    row = task(state=State.PROVISIONAL, assignee=None, done_condition=None)
    assert move(row, State.CANCELLED, tab("alpha"), cancel_reason="mistake") == []


def test_a_cancel_needs_a_reason() -> None:
    assert move(task(), State.CANCELLED, tab("alpha")) == ["cancel_reason_required"]
    assert move(task(), State.CANCELLED, tab("alpha"), cancel_reason="dropped") == []


@pytest.mark.parametrize("to", [State.DONE, State.CANCELLED])
def test_a_standing_row_with_an_open_row_below_is_not_closed(to: State) -> None:
    row = task(permanent_key="task:waiting:alpha", state=State.DOING)
    after = row.with_changes(state=to, done_evidence="x", cancel_reason="r")
    assert move_problems(row, after, PROJECT, HUMAN, open_below=[subtask()]) == ["permanent_cannot_close"]


@pytest.mark.parametrize("to", [State.DONE, State.CANCELLED])
def test_a_standing_row_with_no_open_row_below_is_closed_like_any_other(to: State) -> None:
    row = task(permanent_key="task:waiting:alpha", state=State.DOING)
    after = row.with_changes(state=to, done_evidence="x", cancel_reason="r")
    assert move_problems(row, after, PROJECT, HUMAN, open_below=[]) == []


def test_a_done_row_may_be_reopened_and_a_cancelled_row_brought_back() -> None:
    assert move(task(state=State.DONE, done_evidence="x", **ESTIMATES), State.DOING, tab("alpha")) == []
    assert move(task(state=State.CANCELLED, cancel_reason="r"), State.TODO, tab("alpha")) == []


def test_a_row_may_be_put_away_for_someday_and_taken_up_again() -> None:
    assert move(task(due=None), State.SOMEDAY, tab("alpha")) == []
    assert move(task(state=State.SOMEDAY, due=None), State.TODO, tab("alpha")) == []
    assert move(task(due="2026-12-20"), State.SOMEDAY, tab("alpha")) == ["someday_has_no_dates"]


@pytest.mark.parametrize("row", [task, subtask])
def test_a_task_or_subtask_is_not_taken_up_without_its_three_estimates(row) -> None:
    owner = tab("alpha")
    parent = PROJECT if row is task else TASK
    assert move(row(), State.DOING, owner, parent=parent) == [f"missing_field:{name}" for name in ESTIMATES]
    for name in ESTIMATES:
        left = {key: value for key, value in ESTIMATES.items() if key != name}
        assert move(row(**left), State.DOING, owner, parent=parent) == [f"missing_field:{name}"]
    assert move(row(**ESTIMATES), State.DOING, owner, parent=parent) == []


@pytest.mark.parametrize("row", [task, subtask])
def test_a_task_or_subtask_is_not_done_without_its_three_actuals(row) -> None:
    owner = tab("alpha")
    parent = PROJECT if row is task else TASK
    done = dict(state=State.DOING, done_evidence="commit")
    assert move(row(**done), State.DONE, owner, parent=parent) == [f"missing_field:{name}" for name in ACTUALS]
    for name in ACTUALS:
        left = {key: value for key, value in ACTUALS.items() if key != name}
        assert move(row(**done, **left), State.DONE, owner, parent=parent) == [f"missing_field:{name}"]
    assert move(row(**done, **ACTUALS), State.DONE, owner, parent=parent) == []


def test_a_value_of_zero_is_a_value_for_the_estimates_and_the_actuals() -> None:
    zeros = {name: 0.0 for name in (*ESTIMATES, *ACTUALS)}
    assert move(task(**zeros), State.DOING, tab("alpha")) == []
    assert move(task(state=State.DOING, done_evidence="commit", **zeros), State.DONE, tab("alpha")) == []


def test_a_standing_row_and_a_question_of_the_operator_are_asked_for_no_estimate_and_no_actual() -> None:
    assert move(task(permanent_key="task:waiting:alpha"), State.DOING, tab("alpha")) == []
    question = operator_subtask()
    assert move(question, State.DOING, tab("alpha", "tab-alpha"), parent=TASK) == []
    assert move(question.with_changes(state=State.DOING), State.DONE, tab("alpha", "tab-alpha"), parent=TASK) == []


def test_a_row_that_is_still_provisional_or_is_cancelled_is_asked_for_no_estimate() -> None:
    assert move(task(state=State.PROVISIONAL), State.CANCELLED, tab("alpha"), cancel_reason="mistake") == []
    assert move(task(state=State.DOING), State.CANCELLED, tab("alpha"), cancel_reason="dropped") == []


def test_the_operators_own_hand_is_asked_for_the_same_values() -> None:
    assert move(task(), State.DOING, HUMAN) == [f"missing_field:{name}" for name in ESTIMATES]
    assert move(task(state=State.DOING, done_evidence="x"), State.DONE, HUMAN) == [f"missing_field:{name}" for name in ACTUALS]


def open_prerequisite(item_id: int, state: State = State.TODO):
    return task(id=item_id, state=state)


@pytest.mark.parametrize("to", [State.DOING, State.DONE])
def test_a_row_whose_dependency_is_not_done_or_cancelled_is_not_taken_up_or_done(to: State) -> None:
    owner = tab("alpha")
    row = task(state=State.TODO if to is State.DOING else State.DOING, done_evidence="x", **ESTIMATES, **ACTUALS)
    for open_state in (State.TODO, State.DOING, State.WAITING, State.SOMEDAY, State.PROVISIONAL):
        prerequisites = [open_prerequisite(7, open_state)]
        assert move_problems(row, row.with_changes(state=to), PROJECT, owner, prerequisites) == ["dependency_open:7"]


def test_a_row_is_refused_once_for_each_dependency_that_is_still_open() -> None:
    row = task(**ESTIMATES)
    prerequisites = [open_prerequisite(7), task(id=8, state=State.DONE, done_evidence="x"), open_prerequisite(9, State.DOING)]
    assert move_problems(row, row.with_changes(state=State.DOING), PROJECT, tab("alpha"), prerequisites) == ["dependency_open:7", "dependency_open:9"]


@pytest.mark.parametrize("closed", [State.DONE, State.CANCELLED])
def test_a_row_whose_dependencies_are_all_closed_is_taken_up_and_done(closed: State) -> None:
    owner = tab("alpha")
    prerequisite = task(id=7, state=closed, done_evidence="x", cancel_reason="dropped")
    assert move_problems(task(**ESTIMATES), task(**ESTIMATES, state=State.DOING), PROJECT, owner, [prerequisite]) == []
    doing = task(state=State.DOING, **ACTUALS)
    assert move_problems(doing, doing.with_changes(state=State.DONE, done_evidence="x"), PROJECT, owner, [prerequisite]) == []


def test_a_row_may_be_put_to_wait_put_away_or_cancelled_while_its_dependency_is_open() -> None:
    owner = tab("alpha")
    prerequisites = [open_prerequisite(7)]
    row = task(state=State.DOING)
    assert move_problems(row, row.with_changes(state=State.WAITING), PROJECT, owner, prerequisites) == []
    assert move_problems(row, row.with_changes(state=State.CANCELLED, cancel_reason="dropped"), PROJECT, owner, prerequisites) == []
    todo = task(due=None)
    assert move_problems(todo, todo.with_changes(state=State.SOMEDAY), PROJECT, owner, prerequisites) == []
    waiting = task(state=State.WAITING)
    assert move_problems(waiting, waiting.with_changes(state=State.TODO), PROJECT, owner, prerequisites) == []
