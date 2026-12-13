"""The real-shape notebooks have the shapes the one-of-each sample never had: every working row under a standing project, long tier names
three levels deep, many questions of the operator (some answered, some only a human answers), a provisional goal and project left by a
stock-taking, rows that depend on each other without a start day, overdue rows."""
from __future__ import annotations

from collections import Counter

from backend.deck.rules.priority_order import RANKED_LEVELS
from backend.deck.sample.real_shape_books import (PERSONAL_TIERS, PROVISIONAL_TASKS, QUESTIONS_PER_TAB, TASKS_PER_TAB, WORK_TIERS, open_real_shape)
from backend.deck.sample.sample_deck import SAMPLE_TODAY
from backend.deck.service import read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, Level, LinkKind, State


def test_the_personal_notebook_has_a_tab_for_each_tier_and_its_questions_under_the_waiting_task() -> None:
    database, rows = open_real_shape()
    items = {item.id: item for item in read_service.list_items(database)}
    assert len(rows.standing_projects) == len(PERSONAL_TIERS) and len(rows.questions) == QUESTIONS_PER_TAB * len(PERSONAL_TIERS)
    assert {items[question].parent_id for question in rows.questions} == set(rows.standing_waiting_tasks.values())
    assert all(items[question].assignee == OPERATOR for question in rows.questions)
    assert Counter(items[question].state for question in rows.questions) == {State.DONE: len(PERSONAL_TIERS), State.TODO: 2 * len(PERSONAL_TIERS)}
    assert sum(items[question].needs_human for question in rows.questions) == len(PERSONAL_TIERS)


def test_every_working_row_sits_under_the_standing_project_of_its_tab_and_the_names_are_long_and_deep() -> None:
    database, rows = open_real_shape()
    items = {item.id: item for item in read_service.list_items(database)}
    tasks = [item for item in items.values() if item.level is Level.TASK and item.permanent_key is None and item.state is not State.PROVISIONAL
             and items[item.parent_id].permanent_key is not None]
    assert len(tasks) == TASKS_PER_TAB * len(PERSONAL_TIERS) and {task.parent_id for task in tasks} == set(rows.standing_projects.values())
    longest = max(PERSONAL_TIERS, key=lambda tier: len(tier[1]))[1]
    assert len(longest) > 25 and longest.count("/") == 2 and any(longest in item.title or longest in (item.owner or "") for item in items.values())


def test_the_standing_goal_is_the_first_row_and_the_stock_taking_left_a_provisional_goal_and_project_without_a_confirmed_task() -> None:
    database, rows = open_real_shape()
    items = {item.id: item for item in read_service.list_items(database)}
    assert min(items) == rows.standing_goal and items[rows.standing_goal].state is State.PROVISIONAL
    assert items[rows.provisional_goal].state is State.PROVISIONAL and items[rows.provisional_project].parent_id == rows.provisional_goal
    underneath = [item for item in items.values() if item.parent_id == rows.provisional_project]
    assert len(underneath) == PROVISIONAL_TASKS and {item.state for item in underneath} == {State.PROVISIONAL}
    assert read_service.count_provisional_open(database) == PROVISIONAL_TASKS


def test_the_order_leaves_the_provisional_tasks_out_and_has_overdue_rows_and_a_chain_of_dependencies_with_no_start_day() -> None:
    database, rows = open_real_shape()
    ordered = read_service.ordered_items(database, today=SAMPLE_TODAY)
    assert ordered and all(item.state is not State.PROVISIONAL and item.level in RANKED_LEVELS for item in ordered)
    assert any(item.due and item.due < SAMPLE_TODAY.isoformat() for item in ordered)
    depends = [link for link in read_service.list_links(database) if link.kind is LinkKind.DEPENDS]
    items = {item.id: item for item in read_service.list_items(database)}
    assert len(depends) >= 5 and all(items[link.item_id].start_planned is None for link in depends)


def test_the_work_notebook_has_three_tabs_and_nothing_above_their_standing_rows() -> None:
    database, rows = open_real_shape(personal=False)
    goals = [item for item in read_service.list_items(database) if item.level is Level.GOAL]
    assert [goal.id for goal in goals] == [rows.standing_goal] and rows.provisional_goal is None
    assert len(rows.standing_projects) == len(WORK_TIERS) and len(rows.questions) == QUESTIONS_PER_TAB * len(WORK_TIERS)


def test_a_notebook_can_be_made_into_a_file_and_read_again(tmp_path) -> None:
    database, rows = open_real_shape(tmp_path / "real.sqlite")
    count = len(read_service.list_items(database))
    database.close()
    with DeckDatabase.open(tmp_path / "real.sqlite") as again:
        assert len(read_service.list_items(again)) == count and read_service.get_item(again, rows.standing_goal).state is State.PROVISIONAL
