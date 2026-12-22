"""A task directly under a milestone: a day with no deliverable (an application) needs no project to hold it. The task's one parent is the milestone (never a line, so a task of a project is
counted once), its due day may not be after the milestone's (`task_after_milestone`), the milestone's progress counts the projects tied to it and these tasks each as done of all, and the
question Deck puts on the milestone waits for the tasks as it waits for the projects."""
from __future__ import annotations

import pytest

from backend.deck.doors import book_reader
from backend.deck.refused import Refused
from backend.deck.rules.milestone_members import direct_tasks_of, projects_of
from backend.deck.rules.milestone_progress import milestone_progress_of
from backend.deck.service import item_service, link_service, read_service
from backend.deck.service.milestone_question_service import refresh
from backend.deck.store import question_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import Level, LinkKind, State
from backend.tests.deck.builders import ESTIMATES, HUMAN, build_tree, milestone, tab, task

ALPHA = tab("alpha", "tab-alpha")
PROOF = "https://example.test/proof"
ACTUALS = {"actual_head_pct": 1.0, "actual_children_pct": 1.0, "actual_hours": 1.0}


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def made_milestone(database: DeckDatabase, **changes) -> int:
    return item_service.create_item(database, HUMAN, milestone(**changes)).id or 0


def made_task(database: DeckDatabase, parent_id: int, **changes) -> int:
    return item_service.create_item(database, ALPHA, task(parent_id=parent_id, **changes)).id or 0


def close(database: DeckDatabase, item_id: int, state: State = State.DONE) -> None:
    if state is State.CANCELLED:
        item_service.move_state(database, HUMAN, item_id, State.CANCELLED, reason="not needed")
    else:
        item_service.move_state(database, HUMAN, item_id, State.DONE, evidence=PROOF, filled=ACTUALS)


def reparent(database: DeckDatabase, item_id: int, parent_id: int) -> None:
    with database.transaction() as connection:
        item_service.reparent_within(connection, database.stamp(None), ALPHA, item_id, parent_id)


def last_question(database: DeckDatabase, milestone_id: int):
    with database.reading() as connection:
        return question_rows.last_of(connection, milestone_id)


def progress_json(database: DeckDatabase, milestone_id: int) -> dict:
    return next(row for row in book_reader.read_rows(database, "personal") if row["id"] == milestone_id)["progress"]


def test_a_tab_makes_a_task_directly_under_a_milestone_and_the_parent_is_the_milestone(database: DeckDatabase) -> None:
    milestone_id = made_milestone(database)
    found = read_service.get_item(database, made_task(database, milestone_id))
    assert (found.level, found.parent_id) == (Level.TASK, milestone_id)
    assert read_service.list_links(database) == []


def test_a_task_under_a_row_that_is_none_of_a_project_a_theme_and_a_milestone_is_still_refused(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: made_task(database, ids["task"])) == ["parent_must_be:project_or_goal_or_milestone"]


def test_a_task_is_not_tied_to_a_milestone_by_a_line(database: DeckDatabase) -> None:
    milestone_id = made_milestone(database)
    ids = build_tree(database)
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["task"], LinkKind.MILESTONE, milestone_id)) == ["milestone_line_project_or_milestone_to_milestone"]


def test_a_task_due_after_its_milestone_is_refused_when_made_and_when_its_due_day_is_written(database: DeckDatabase) -> None:
    milestone_id = made_milestone(database, due="2026-12-15")
    assert codes(lambda: made_task(database, milestone_id, due="2026-12-16")) == ["task_after_milestone"]
    on_the_day = made_task(database, milestone_id, due="2026-12-15")
    assert codes(lambda: item_service.update_item(database, ALPHA, on_the_day, {"due": "2026-12-16"})) == ["task_after_milestone"]
    assert item_service.update_item(database, ALPHA, on_the_day, {"due": "2026-12-10"}).item.due == "2026-12-10"


def test_a_task_moved_under_an_earlier_milestone_than_its_day_is_refused(database: DeckDatabase) -> None:
    milestone_id = made_milestone(database, due="2026-12-15")
    ids = build_tree(database)
    assert read_service.get_item(database, ids["task"]).due == "2026-12-20"
    assert codes(lambda: reparent(database, ids["task"], milestone_id)) == ["task_after_milestone"]


def test_a_task_moved_under_a_milestone_it_fits_is_put_there_and_takes_the_question_into_account(database: DeckDatabase) -> None:
    milestone_id = made_milestone(database, due="2026-12-28")
    ids = build_tree(database)
    reparent(database, ids["task"], milestone_id)
    assert read_service.get_item(database, ids["task"]).parent_id == milestone_id
    assert progress_json(database, milestone_id) == {"projects": {"done": 0, "total": 0}, "tasks": {"done": 0, "total": 1}}


def test_a_task_with_no_due_day_under_a_milestone_is_not_asked_for_one(database: DeckDatabase) -> None:
    milestone_id = made_milestone(database, due="2026-12-15")
    assert read_service.get_item(database, made_task(database, milestone_id, due=None, start_planned=None)).due is None


def test_a_milestone_moved_to_an_earlier_day_does_not_freeze_the_tasks_under_it(database: DeckDatabase) -> None:
    milestone_id = made_milestone(database, due="2026-12-28")
    task_id = made_task(database, milestone_id, due="2026-12-20")
    item_service.update_item(database, HUMAN, milestone_id, {"due": "2026-12-10"})
    assert item_service.update_item(database, ALPHA, task_id, {"title": "renamed"}).item.title == "renamed"
    close(database, task_id)
    assert read_service.get_item(database, task_id).state is State.DONE


def test_the_members_of_a_milestone_are_its_projects_and_its_direct_tasks_and_not_the_tasks_of_a_project(database: DeckDatabase) -> None:
    ids = build_tree(database)
    milestone_id = made_milestone(database)
    link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, milestone_id)
    direct = made_task(database, milestone_id)
    items, links = read_service.list_items(database), read_service.list_links(database)
    subject = read_service.get_item(database, milestone_id)
    assert [row.id for row in projects_of(subject, items, links)] == [ids["project"]]
    assert [row.id for row in direct_tasks_of(subject, items, links)] == [direct]


def test_the_progress_of_a_milestone_counts_projects_and_direct_tasks_apart_and_leaves_a_cancelled_row_out(database: DeckDatabase) -> None:
    ids = build_tree(database)
    milestone_id = made_milestone(database)
    link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, milestone_id)
    first, _, dropped = (made_task(database, milestone_id) for _ in range(3))
    close(database, first)
    close(database, dropped, State.CANCELLED)
    found = milestone_progress_of(read_service.get_item(database, milestone_id), read_service.list_items(database), read_service.list_links(database))
    assert (found.projects.done, found.projects.total, found.tasks.done, found.tasks.total) == (0, 1, 1, 2)
    assert progress_json(database, milestone_id) == {"projects": {"done": 0, "total": 1}, "tasks": {"done": 1, "total": 2}}


def test_the_progress_of_a_milestone_counts_the_direct_tasks_of_the_milestones_under_it(database: DeckDatabase) -> None:
    upper = made_milestone(database, title="Upper", due="2027-01-30")
    lower = made_milestone(database, title="Lower")
    link_service.add_link(database, ALPHA, lower, LinkKind.MILESTONE, upper)
    close(database, made_task(database, lower))
    made_task(database, upper)
    assert progress_json(database, upper) == {"projects": {"done": 0, "total": 0}, "tasks": {"done": 1, "total": 2}}


def test_the_progress_of_a_milestone_is_not_the_shape_of_a_projects_and_no_other_level_has_the_milestones(database: DeckDatabase) -> None:
    ids = build_tree(database)
    milestone_id = made_milestone(database)
    rows = {row["id"]: row for row in book_reader.read_rows(database, "personal")}
    assert set(rows[milestone_id]["progress"]) == {"projects", "tasks"} and "tasks" not in rows[ids["project"]]["progress"]
    assert rows[ids["goal"]]["progress"] is None and rows[ids["task"]]["progress"] is None


def test_a_milestone_with_direct_tasks_only_is_asked_when_they_are_all_closed(database: DeckDatabase) -> None:
    milestone_id = made_milestone(database)
    first, second = made_task(database, milestone_id), made_task(database, milestone_id)
    close(database, first)
    assert last_question(database, milestone_id) is None and refresh(database) == []
    close(database, second, State.CANCELLED)
    asked = last_question(database, milestone_id)
    assert asked is not None and asked.answer is None and "直に付いたタスク" in asked.title


def test_an_open_direct_task_keeps_the_question_away_and_a_new_one_takes_it_back(database: DeckDatabase) -> None:
    ids = build_tree(database)
    milestone_id = made_milestone(database)
    link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, milestone_id)
    open_task = made_task(database, milestone_id)
    close(database, ids["task"])
    close(database, ids["project"])
    assert last_question(database, milestone_id) is None
    close(database, open_task)
    assert last_question(database, milestone_id) is not None
    made_task(database, milestone_id, title="one more")
    assert last_question(database, milestone_id) is None


def test_a_closed_direct_task_that_opens_again_takes_the_question_back(database: DeckDatabase) -> None:
    milestone_id = made_milestone(database)
    task_id = made_task(database, milestone_id, **ESTIMATES)
    close(database, task_id)
    assert last_question(database, milestone_id) is not None
    item_service.move_state(database, HUMAN, task_id, State.DOING)
    assert last_question(database, milestone_id) is None
