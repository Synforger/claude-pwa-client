"""A project or a task is not done (nor cancelled) while an open row stands below it: `open_row_below:<number>` for each, the same judgement for both closes, a provisional row kept as it stood
included. Nothing is written when it is refused, and the row goes through once the rows below are closed."""
from __future__ import annotations

import pytest

from backend.deck.refused import Refused
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, State
from backend.tests.deck.builders import ACTUALS, HUMAN, build_tree, operator_subtask, subtask, tab

ALPHA = tab("alpha", "tab-alpha")


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def test_a_task_is_not_done_while_a_request_below_it_is_open_and_nothing_is_written(database: DeckDatabase) -> None:
    ids = build_tree(database)
    request = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"])).id
    item_service.record_actual(database, ALPHA, ids["task"], head_pct=1.5, children_pct=2.5, hours=3.5)
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["task"], State.DONE, evidence="done https://example.test/proof")) == [f"open_row_below:{request}"]
    assert read_service.get_item(database, ids["task"]).state is not State.DONE


def test_every_open_row_below_is_named_at_any_depth_and_a_closed_one_is_not(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first = item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"], title="first")).id
    second = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"], title="second")).id
    closed = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"], title="closed")).id
    item_service.move_state(database, HUMAN, closed, State.CANCELLED, reason="not needed")
    item_service.record_actual(database, ALPHA, ids["task"], head_pct=1.5, children_pct=2.5, hours=3.5)
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["task"], State.DONE, evidence="done https://example.test/proof")) == [f"open_row_below:{first}", f"open_row_below:{second}"]


def test_a_project_is_not_done_while_a_task_below_it_is_open(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["project"], State.DONE, evidence="done https://example.test/proof")) == [f"open_row_below:{ids['task']}"]


def test_cancelling_is_judged_the_same_way(database: DeckDatabase) -> None:
    ids = build_tree(database)
    request = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"])).id
    assert codes(lambda: item_service.move_state(database, HUMAN, ids["task"], State.CANCELLED, reason="drop")) == [f"open_row_below:{request}"]


def test_a_task_is_done_once_the_rows_below_are_closed(database: DeckDatabase) -> None:
    ids = build_tree(database)
    request = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"])).id
    item_service.move_state(database, HUMAN, request, State.DONE, evidence="answered https://example.test/proof")
    item_service.record_actual(database, ALPHA, ids["task"], head_pct=1.5, children_pct=2.5, hours=3.5)
    assert item_service.move_state(database, ALPHA, ids["task"], State.DONE, evidence="done https://example.test/proof").item.state is State.DONE


def test_a_provisional_task_kept_as_it_stood_is_not_closed_over_an_open_row_either(database: DeckDatabase) -> None:
    ids = build_tree(database)
    from backend.tests.deck.builders import task
    held = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="kept", state=State.PROVISIONAL, **ACTUALS)).id
    below = item_service.create_item(database, ALPHA, subtask(parent_id=held, state=State.PROVISIONAL)).id
    assert codes(lambda: item_service.move_state(database, ALPHA, held, State.DONE, evidence="done https://example.test/proof")) == [f"open_row_below:{below}"]
    assert read_service.get_item(database, held).state is State.PROVISIONAL


def test_a_row_of_a_level_that_holds_nothing_below_it_is_closed_as_before(database: DeckDatabase) -> None:
    ids = build_tree(database)
    request = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"], assignee=OPERATOR)).id
    assert item_service.move_state(database, HUMAN, request, State.DONE, evidence="answered https://example.test/proof").item.state is State.DONE
