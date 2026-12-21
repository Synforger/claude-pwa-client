"""The estimate of a row above is the sum of the estimates below it: written by itself when an estimate under it is put or changed
(the value that went is kept in the record), refused by hand while rows under it hold one (`estimate_from_children`), the same
number as the totals, and a goal holds none. Uses a file in memory only."""
from __future__ import annotations

import pytest

from backend.deck.item import ESTIMATE_FIELDS
from backend.deck.refused import Refused
from backend.deck.rules.estimate_rollup import rolled_up
from backend.deck.rules.totals import totals_of
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, Level
from backend.tests.deck.builders import HUMAN, build_tree, goal, milestone, project, subtask, tab, task

ALPHA = tab("alpha", "tab-alpha")


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def estimate(database: DeckDatabase, item_id: int) -> tuple[float | None, ...]:
    row = read_service.get_item(database, item_id)
    return tuple(getattr(row, name) for name in ESTIMATE_FIELDS)


def two_tasks(database: DeckDatabase) -> dict[str, int]:
    """`build_tree` (a task with 1.0, 2.0, 3.0) and a second task under the same project with 0.5, 1.0, 1.5."""
    ids = build_tree(database)
    ids["second"] = item_service.create_item(
        database, ALPHA, task(parent_id=ids["project"], title="second", estimate_head_pct=0.5, estimate_children_pct=1.0, estimate_hours=1.5)).id
    return ids


def test_a_project_takes_the_sum_of_its_tasks_when_an_estimate_under_it_is_put(database: DeckDatabase) -> None:
    ids = two_tasks(database)
    assert estimate(database, ids["project"]) == (1.5, 3.0, 4.5)
    assert totals_of(ids["project"], read_service.list_items(database)).estimate is not None
    assert estimate(database, ids["goal"]) == (None, None, None)


def test_a_milestone_a_project_sits_under_holds_no_estimate_and_the_project_still_takes_the_sum(database: DeckDatabase) -> None:
    held_by = item_service.create_item(database, HUMAN, milestone(title="the day")).id or 0
    under = item_service.create_item(database, HUMAN, project(parent_id=held_by, title="under the day")).id or 0
    item_service.create_item(database, ALPHA, task(parent_id=under, title="work", estimate_head_pct=1.0, estimate_children_pct=2.0, estimate_hours=3.0))
    assert estimate(database, under) == (1.0, 2.0, 3.0)
    assert estimate(database, held_by) == (None, None, None)


def test_the_stored_sum_is_the_same_number_as_the_totals(database: DeckDatabase) -> None:
    ids = two_tasks(database)
    total = read_service.totals_under(database, ids["project"]).estimate
    assert (total.head_pct, total.children_pct, total.hours) == estimate(database, ids["project"])


def test_a_change_of_an_estimate_below_changes_the_row_above_and_the_record_keeps_the_value_that_went(database: DeckDatabase) -> None:
    ids = two_tasks(database)
    item_service.update_item(database, ALPHA, ids["second"], {"estimate_hours": 5.5})
    assert estimate(database, ids["project"]) == (1.5, 3.0, 8.5)
    lines = [(event.kind, event.payload) for event in read_service.events_of(database, ids["project"]) if event.kind is EventKind.ESTIMATE_CHANGED]
    assert lines[-1] == (EventKind.ESTIMATE_CHANGED, {"estimate_hours": {"from": 4.5, "to": 8.5}, "auto": "children_sum"})


def test_a_task_that_holds_requests_with_estimates_takes_their_sum_and_the_project_above_follows(database: DeckDatabase) -> None:
    ids = build_tree(database)
    for number in (1, 2):
        item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"], title=f"step {number}", estimate_head_pct=0.25,
                                                          estimate_children_pct=0.5, estimate_hours=1.0))
    assert estimate(database, ids["task"]) == (0.5, 1.0, 2.0)
    assert estimate(database, ids["project"]) == (0.5, 1.0, 2.0)


def test_an_estimate_above_is_not_written_by_hand_while_a_row_below_holds_one(database: DeckDatabase) -> None:
    ids = two_tasks(database)
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["project"], {"estimate_hours": 99.0})) == ["estimate_from_children"]
    assert codes(lambda: item_service.update_item(database, HUMAN, ids["project"], {"estimate_head_pct": 9.0})) == ["estimate_from_children"]
    assert estimate(database, ids["project"]) == (1.5, 3.0, 4.5)
    item_service.update_item(database, ALPHA, ids["project"], {"description": "words stay free"})


def test_a_row_with_nothing_estimated_below_is_written_by_hand(database: DeckDatabase) -> None:
    ids = build_tree(database)
    bare = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="bare")).id
    item_service.create_item(database, ALPHA, subtask(parent_id=bare, title="a step"))
    item_service.update_item(database, ALPHA, bare, {"estimate_hours": 2.0})
    assert estimate(database, bare)[2] == 2.0


def test_a_task_moved_under_another_project_takes_its_estimate_with_it(database: DeckDatabase) -> None:
    ids = two_tasks(database)
    other = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], title="other")).id or 0
    with database.transaction() as connection:
        item_service.reparent_within(connection, database.stamp(None), HUMAN, ids["second"], other)
    assert estimate(database, ids["project"]) == (1.0, 2.0, 3.0)
    assert estimate(database, other) == (0.5, 1.0, 1.5)


def test_a_sum_written_again_with_the_same_numbers_adds_no_line_of_the_record(database: DeckDatabase) -> None:
    ids = two_tasks(database)
    before = len(read_service.events_of(database, ids["project"]))
    item_service.update_item(database, ALPHA, ids["second"], {"estimate_hours": 1.5, "description": "same estimate"})
    assert len(read_service.events_of(database, ids["project"])) == before


def test_the_rule_stops_below_a_goal_and_leaves_a_row_with_no_estimate_below_as_it_is() -> None:
    rows = {1: goal(id=1), 2: project(id=2, parent_id=1), 3: task(id=3, parent_id=2, estimate_hours=2.0)}
    assert [row.id for row in rolled_up(rows, 2)] == [2]
    assert rolled_up({1: goal(id=1), 2: project(id=2, parent_id=1, estimate_hours=7.0)}, 2) == []
    assert all(row.level is not Level.GOAL for row in rolled_up(rows, 3))


def test_the_sample_notebook_holds_the_sum_of_the_estimates_under_each_project_and_refuses_a_hand_written_one(sample) -> None:
    database, rows = sample
    deck, client = rows.project_deck, rows.project_client
    under_deck = [read_service.get_item(database, item_id) for item_id in (rows.task_done, rows.task_blocking, rows.task_blocked,
                                                                           rows.task_provisional, rows.task_cancelled)]
    wanted = tuple(round(sum(getattr(row, name) or 0.0 for row in under_deck), 6) for name in ESTIMATE_FIELDS)
    assert estimate(database, deck) == wanted and wanted != (0.0, 0.0, 0.0)
    total = read_service.totals_under(database, deck).estimate
    assert (total.head_pct, total.children_pct, total.hours) == wanted
    assert estimate(database, client) == (0.0, 0.0, 2.0)
    assert codes(lambda: item_service.update_item(database, ALPHA, deck, {"estimate_hours": 0.5})) == ["estimate_from_children"]
    assert codes(lambda: item_service.update_item(database, HUMAN, client, {"estimate_head_pct": 9.0})) == ["estimate_from_children"]
