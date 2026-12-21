"""Which lines between rows are allowed."""
from __future__ import annotations

from backend.deck.link import Link
from backend.deck.rules.link_rules import link_problems, makes_loop
from backend.deck.vocabulary import LinkKind
from backend.tests.deck.builders import goal, milestone, project, subtask, task

DEPENDS = LinkKind.DEPENDS


def depends(item_id: int, other_id: int) -> Link:
    return Link(DEPENDS, item_id, other_id)


def test_a_dependency_between_two_tasks_is_allowed() -> None:
    assert link_problems(DEPENDS, task(id=1), task(id=2), None, []) == []


def test_a_dependency_may_join_a_subtask_and_a_task() -> None:
    assert link_problems(DEPENDS, subtask(id=1), task(id=2), None, []) == []


def test_a_dependency_of_a_theme_or_a_milestone_is_refused() -> None:
    assert link_problems(DEPENDS, goal(id=1), goal(id=2), None, []) == ["depends_only_task_subtask_or_project"]
    assert link_problems(DEPENDS, task(id=1), goal(id=2), None, []) == ["depends_only_task_subtask_or_project"]
    assert link_problems(DEPENDS, milestone(id=1), project(id=2), None, []) == ["depends_only_task_subtask_or_project"]


def test_a_project_waits_on_a_project_and_never_on_another_level() -> None:
    assert link_problems(DEPENDS, project(id=1), project(id=2), None, []) == []
    assert link_problems(DEPENDS, project(id=1), task(id=2), None, []) == ["depends_same_level"]
    assert link_problems(DEPENDS, task(id=1), project(id=2), None, []) == ["depends_same_level"]
    assert link_problems(DEPENDS, subtask(id=1), project(id=2), None, []) == ["depends_same_level"]


def test_two_projects_that_wait_on_each_other_close_a_loop() -> None:
    assert link_problems(DEPENDS, project(id=1), project(id=2), None, [depends(2, 3), depends(3, 1)]) == ["dependency_loop"]


def test_a_line_to_itself_is_refused() -> None:
    assert link_problems(DEPENDS, task(id=1), task(id=1), None, []) == ["link_to_itself"]


def test_a_loop_of_two_or_of_three_is_refused() -> None:
    assert link_problems(DEPENDS, task(id=1), task(id=2), None, [depends(2, 1)]) == ["dependency_loop"]
    assert link_problems(DEPENDS, task(id=1), task(id=2), None, [depends(2, 3), depends(3, 1)]) == ["dependency_loop"]


def test_a_line_that_closes_no_loop_is_allowed_in_a_diamond() -> None:
    lines = [depends(2, 3), depends(2, 4), depends(3, 5), depends(4, 5)]
    assert not makes_loop(lines, 1, 2)
    assert not makes_loop(lines, 5, 6)
    assert makes_loop(lines, 5, 2)


def test_related_and_duplicate_may_join_any_two_rows_and_close_no_loop() -> None:
    assert link_problems(LinkKind.RELATED, goal(id=1), task(id=2), None, []) == []
    assert link_problems(LinkKind.DUPLICATE, task(id=1), task(id=2), None, [depends(2, 1)]) == []


def test_a_wait_on_another_file_carries_the_files_name_and_no_row() -> None:
    assert link_problems(DEPENDS, task(id=1), None, "shared", []) == []
    assert link_problems(DEPENDS, task(id=1), task(id=2), "shared", []) == ["need_other_or_external"]
    assert link_problems(DEPENDS, task(id=1), None, None, []) == ["need_other_or_external"]


def test_only_a_dependency_of_a_task_subtask_or_project_waits_on_another_file() -> None:
    assert link_problems(LinkKind.RELATED, task(id=1), None, "shared", []) == ["external_only_depends_of_task_subtask_or_project"]
    assert link_problems(DEPENDS, project(id=1), None, "shared", []) == []
    assert link_problems(DEPENDS, goal(id=1), None, "shared", []) == ["external_only_depends_of_task_subtask_or_project"]
