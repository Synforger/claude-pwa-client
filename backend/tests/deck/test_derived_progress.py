"""What a goal and a project come to from the rows under them: the derived state and the progress, never kept."""
from __future__ import annotations

from backend.deck.rules.derived_progress import DerivedState, Progress, derive_all
from backend.deck.vocabulary import State
from backend.tests.deck.builders import goal, project, task

GOAL, PROJECT = 1, 2


def tasks(*states: State, first_id: int = 10) -> list:
    return [task(id=first_id + place, parent_id=PROJECT, state=state) for place, state in enumerate(states)]


def project_of(*states: State, **changes):
    rows = [goal(id=GOAL), project(id=PROJECT, parent_id=GOAL, **changes), *tasks(*states)]
    return derive_all(rows)[PROJECT]


def test_a_cancelled_task_is_left_out_of_the_total() -> None:
    found = project_of(State.DONE, State.DONE, State.CANCELLED, State.TODO)
    assert (found.progress.done, found.progress.total, found.progress.todo) == (2, 3, 1)


def test_a_project_whose_tasks_have_all_not_begun_is_to_do_whatever_the_owner_wrote() -> None:
    found = project_of(State.TODO, State.SOMEDAY, State.PROVISIONAL, state=State.DOING)
    assert found.state is DerivedState.TODO
    assert found.progress == Progress(done=0, total=3, doing=0, waiting=0, todo=3, estimate_pct=None, actual_pct=None)


def test_one_task_that_is_doing_makes_the_project_doing() -> None:
    assert project_of(State.TODO, State.DOING).state is DerivedState.DOING


def test_one_task_done_while_others_are_open_makes_the_project_doing() -> None:
    assert project_of(State.TODO, State.DONE).state is DerivedState.DOING


def test_a_waiting_task_counts_as_begun() -> None:
    found = project_of(State.TODO, State.WAITING)
    assert found.state is DerivedState.DOING and found.progress.waiting == 1


def test_no_open_task_and_one_done_makes_the_project_ready_to_be_closed() -> None:
    found = project_of(State.DONE, State.CANCELLED, State.DONE)
    assert found.state is DerivedState.DONE_READY and (found.progress.done, found.progress.total) == (2, 2)


def test_a_project_with_no_task_or_only_cancelled_ones_has_not_begun() -> None:
    assert project_of().state is DerivedState.TODO
    found = project_of(State.CANCELLED)
    assert found.state is DerivedState.TODO and found.progress.total == 0


def test_the_estimate_and_the_actual_are_the_head_and_the_children_added_up_from_the_leaves() -> None:
    rows = [goal(id=GOAL), project(id=PROJECT, parent_id=GOAL),
            task(id=10, parent_id=PROJECT, estimate_head_pct=1.0, estimate_children_pct=2.0, actual_head_pct=0.5, actual_children_pct=0.25),
            task(id=11, parent_id=PROJECT, estimate_head_pct=0.5)]
    found = derive_all(rows)
    assert (found[PROJECT].progress.estimate_pct, found[PROJECT].progress.actual_pct) == (3.5, 0.75)
    assert (found[GOAL].progress.estimate_pct, found[GOAL].progress.actual_pct) == (3.5, 0.75)


def test_a_goal_counts_its_projects_by_what_their_own_tasks_came_to() -> None:
    rows = [goal(id=GOAL), project(id=2, parent_id=GOAL), project(id=3, parent_id=GOAL), project(id=4, parent_id=GOAL, state=State.DONE),
            project(id=5, parent_id=GOAL, state=State.CANCELLED), task(id=10, parent_id=2, state=State.DOING), task(id=11, parent_id=3)]
    goal_found = derive_all(rows)[GOAL]
    assert goal_found.progress == Progress(done=1, total=3, doing=1, waiting=0, todo=1, estimate_pct=None, actual_pct=None)
    assert goal_found.state is DerivedState.DOING


def test_a_goal_is_ready_to_be_closed_when_every_project_under_it_is_closed_and_one_is_done() -> None:
    rows = [goal(id=GOAL), project(id=2, parent_id=GOAL, state=State.DONE), project(id=3, parent_id=GOAL, state=State.CANCELLED)]
    assert derive_all(rows)[GOAL].state is DerivedState.DONE_READY


def test_a_project_whose_tasks_are_all_done_but_not_closed_keeps_its_goal_open() -> None:
    rows = [goal(id=GOAL), project(id=2, parent_id=GOAL), task(id=10, parent_id=2, state=State.DONE)]
    found = derive_all(rows)
    assert found[2].state is DerivedState.DONE_READY
    assert found[GOAL].state is DerivedState.DOING and found[GOAL].progress.doing == 1


def test_a_task_that_still_sits_directly_under_a_goal_is_counted() -> None:
    rows = [goal(id=GOAL), task(id=10, parent_id=GOAL, state=State.DONE)]
    assert derive_all(rows)[GOAL].state is DerivedState.DONE_READY


def test_only_a_goal_and_a_project_have_one() -> None:
    rows = [goal(id=GOAL), project(id=PROJECT, parent_id=GOAL), *tasks(State.TODO)]
    assert set(derive_all(rows)) == {GOAL, PROJECT}
