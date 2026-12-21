"""Lines between rows, labels, and the standing rows of each tab."""
from __future__ import annotations

import pytest

from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.service import item_service, label_service, link_service, read_service
from backend.deck.sample import legacy_standing
from backend.deck.store import item_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, EventKind, Level, LinkKind, NoticeKind, State
from backend.tests.deck.builders import HUMAN, build_tree, tab, task

ALPHA = tab("alpha", "tab-alpha")


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def two_tasks(database: DeckDatabase) -> tuple[int, int, int]:
    ids = build_tree(database)
    other = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="other")).id
    return ids["task"], other, ids["project"]


def test_a_dependency_is_kept_and_recorded_on_the_row_that_needs(database: DeckDatabase) -> None:
    first, second, _ = two_tasks(database)
    link = link_service.add_link(database, ALPHA, second, LinkKind.DEPENDS, first)
    assert (link.kind, link.item_id, link.other_id, link.id is not None) == (LinkKind.DEPENDS, second, first, True)
    assert read_service.links_of(database, first) == read_service.links_of(database, second) == [link]
    event = read_service.events_of(database, second)[-1]
    assert (event.kind, event.payload) == (EventKind.LINK_ADDED, {"kind": "depends", "other_id": first, "external_db": None})


def test_the_same_line_made_twice_is_one_line_and_one_record(database: DeckDatabase) -> None:
    first, second, _ = two_tasks(database)
    one = link_service.add_link(database, ALPHA, second, "depends", first)
    count = len(read_service.events_of(database))
    assert link_service.add_link(database, ALPHA, second, LinkKind.DEPENDS, first) == one
    assert len(read_service.events_of(database)) == count


def test_a_dependency_that_closes_a_loop_is_refused_and_nothing_is_written(database: DeckDatabase) -> None:
    first, second, _ = two_tasks(database)
    link_service.add_link(database, ALPHA, second, LinkKind.DEPENDS, first)
    count = len(read_service.events_of(database))
    assert codes(lambda: link_service.add_link(database, ALPHA, first, LinkKind.DEPENDS, second)) == ["dependency_loop"]
    assert len(read_service.links_of(database, first)) == 1 and len(read_service.events_of(database)) == count


def test_a_loop_through_a_third_row_is_refused(database: DeckDatabase) -> None:
    first, second, project = two_tasks(database)
    third = item_service.create_item(database, ALPHA, task(parent_id=project, title="third")).id
    link_service.add_link(database, ALPHA, second, LinkKind.DEPENDS, first)
    link_service.add_link(database, ALPHA, third, LinkKind.DEPENDS, second)
    assert codes(lambda: link_service.add_link(database, ALPHA, first, LinkKind.DEPENDS, third)) == ["dependency_loop"]


def test_a_wait_on_another_file_keeps_its_name_and_no_title(database: DeckDatabase) -> None:
    first, _, _ = two_tasks(database)
    link = link_service.add_link(database, ALPHA, first, LinkKind.DEPENDS, external_db="shared")
    assert (link.other_id, link.external_db) == (None, "shared")
    assert link_service.add_link(database, ALPHA, first, LinkKind.DEPENDS, external_db="shared") == link


def test_a_line_to_a_row_that_is_not_there_or_to_nothing_is_refused(database: DeckDatabase) -> None:
    first, _, _ = two_tasks(database)
    assert codes(lambda: link_service.add_link(database, ALPHA, first, LinkKind.DEPENDS, 99)) == ["not_found"]
    assert codes(lambda: link_service.add_link(database, ALPHA, 99, LinkKind.DEPENDS, first)) == ["not_found"]
    assert codes(lambda: link_service.add_link(database, ALPHA, first, LinkKind.DEPENDS)) == ["need_other_or_external"]
    with pytest.raises(ValueError):
        link_service.add_link(database, ALPHA, first, "owns", first)


def test_related_and_duplicate_are_kept_and_close_no_loop(database: DeckDatabase) -> None:
    first, second, _ = two_tasks(database)
    link_service.add_link(database, ALPHA, second, LinkKind.DEPENDS, first)
    assert link_service.add_link(database, ALPHA, first, LinkKind.RELATED, second).kind is LinkKind.RELATED
    assert link_service.add_link(database, ALPHA, first, LinkKind.DUPLICATE, second).kind is LinkKind.DUPLICATE


def test_cutting_the_last_wait_of_a_row_names_the_tab_that_holds_it(database: DeckDatabase) -> None:
    first, second, _ = two_tasks(database)
    link = link_service.add_link(database, ALPHA, second, LinkKind.DEPENDS, first)
    notices = link_service.remove_link(database, ALPHA, link.id)
    assert [(n.kind, n.to, n.item_id, n.detail) for n in notices] == [(NoticeKind.UNBLOCKED, "alpha", second, "task")]
    assert read_service.links_of(database, first) == []
    assert read_service.events_of(database, second)[-1].kind is EventKind.LINK_REMOVED


def test_cutting_one_of_two_waits_or_a_relation_names_no_one(database: DeckDatabase) -> None:
    first, second, _ = two_tasks(database)
    kept = link_service.add_link(database, ALPHA, second, LinkKind.DEPENDS, first)
    wait = link_service.add_link(database, ALPHA, second, LinkKind.DEPENDS, external_db="shared")
    assert link_service.remove_link(database, ALPHA, wait.id) == ()
    related = link_service.add_link(database, ALPHA, first, LinkKind.RELATED, second)
    assert link_service.remove_link(database, ALPHA, related.id) == ()
    assert read_service.links_of(database, second) == [kept]
    assert codes(lambda: link_service.remove_link(database, ALPHA, 999)) == ["not_found"]


def test_a_label_of_the_list_is_tied_once_and_let_go(database: DeckDatabase) -> None:
    ids = build_tree(database)
    label_service.add_to_list(database, ALPHA, "backend", "work on the backend")
    assert label_service.add_label(database, ALPHA, ids["task"], " backend ") is True
    assert label_service.add_label(database, ALPHA, ids["task"], "backend") is False
    assert read_service.labels_of(database, ids["task"]) == ["backend"]
    assert [e.kind for e in read_service.events_of(database, ids["task"])][-1] is EventKind.LABEL_ADDED
    assert label_service.remove_label(database, ALPHA, ids["task"], "backend") is True
    assert label_service.remove_label(database, ALPHA, ids["task"], "backend") is False
    assert read_service.labels_of(database, ids["task"]) == []


def test_a_label_needs_a_name_and_a_row(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: label_service.add_label(database, ALPHA, ids["task"], "  ")) == ["empty_label"]
    assert codes(lambda: label_service.add_label(database, ALPHA, 99, "x")) == ["not_found"]


def test_a_tab_gets_its_standing_project_and_waiting_task_under_the_one_standing_goal(database: DeckDatabase) -> None:
    rows = legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha")
    goal, project, waiting = (read_service.get_item(database, i) for i in (rows.goal_id, rows.project_id, rows.waiting_task_id))
    assert (goal.title, goal.level, goal.deadline) == ("単発の用事", Level.GOAL, None)
    assert (project.title, project.parent_id, project.owner) == ("単発の用事と判断待ち", goal.id, "alpha")
    assert (waiting.title, waiting.parent_id, waiting.assignee, waiting.state) == ("判断待ち", project.id, "alpha", State.DOING)


def test_standing_rows_are_made_once_and_found_again(database: DeckDatabase) -> None:
    first = legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha")
    count = len(read_service.list_items(database))
    assert legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha") == first
    assert len(read_service.list_items(database)) == count


def test_a_second_tab_shares_the_standing_goal_and_has_its_own_project_and_task(database: DeckDatabase) -> None:
    one = legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha")
    two = legacy_standing.ensure_standing_rows(database, tab("beta"), tab_name="client", tier_id="beta")
    assert one.goal_id == two.goal_id and one.project_id != two.project_id and one.waiting_task_id != two.waiting_task_id


def test_a_decision_with_no_parent_goes_under_the_waiting_task_of_the_tab_and_the_rows_are_made_if_missing(database: DeckDatabase) -> None:
    decision = Item(title="Spend?", counterpart_tab="tab-alpha", needs_human=True, due="2026-12-15", recommendation="yes",
                    candidates=("yes", "no"), done_condition="decided")
    made = legacy_standing.add_decision_without_parent(database, ALPHA, tab_name="deck", tier_id="alpha", item=decision)
    waiting = legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha").waiting_task_id
    assert (made.level, made.parent_id, made.assignee) == (Level.SUBTASK, waiting, OPERATOR)
    assert [row.id for row in read_service.list_assigned(database, OPERATOR)] == [made.id]


def test_a_decision_without_a_due_is_refused_and_the_standing_rows_are_not_left_half_made(database: DeckDatabase) -> None:
    bare = Item(title="Spend?", counterpart_tab="tab-alpha", done_condition="decided")
    assert codes(lambda: legacy_standing.add_decision_without_parent(
        database, ALPHA, tab_name="deck", tier_id="alpha", item=bare)) == ["missing_field:due"]
    assert read_service.list_items(database) == []


def standing_with_a_decision(database: DeckDatabase) -> tuple[legacy_standing.StandingRows, int]:
    """The three standing rows of a tab, the goal confirmed, and one open decision under the waiting task."""
    rows = legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha")
    item_service.move_state(database, HUMAN, rows.goal_id, State.TODO)
    decision = Item(title="Spend?", counterpart_tab="tab-alpha", needs_human=True, due="2026-12-15", recommendation="yes",
                    candidates=("yes", "no"), done_condition="decided")
    made = legacy_standing.add_decision_without_parent(database, ALPHA, tab_name="deck", tier_id="alpha", item=decision)
    return rows, made.id or 0


@pytest.mark.parametrize("to", [State.DONE, State.CANCELLED])
def test_a_standing_row_with_an_open_row_below_cannot_be_closed_by_anyone(database: DeckDatabase, to: State) -> None:
    rows, _ = standing_with_a_decision(database)
    for item_id in (rows.goal_id, rows.project_id, rows.waiting_task_id):
        assert codes(lambda: item_service.move_state(database, HUMAN, item_id, to, reason="r", evidence="e https://example.test/proof")) == ["permanent_cannot_close"]
        assert read_service.get_item(database, item_id).state not in (State.DONE, State.CANCELLED)


def test_the_standing_rows_are_cancelled_one_by_one_from_the_bottom_once_nothing_is_open_below(database: DeckDatabase) -> None:
    rows, decision = standing_with_a_decision(database)
    item_service.move_state(database, HUMAN, decision, State.CANCELLED, reason="moved to a real parent")
    for item_id in (rows.waiting_task_id, rows.project_id, rows.goal_id):
        assert item_service.move_state(database, HUMAN, item_id, State.CANCELLED, reason="standing rows are closed").item.state is State.CANCELLED
    assert [read_service.get_item(database, i).state for i in (rows.goal_id, rows.project_id, rows.waiting_task_id)] == [State.CANCELLED] * 3


def test_a_standing_project_and_task_that_nothing_is_open_under_may_be_done(database: DeckDatabase) -> None:
    rows = legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha")
    item_service.move_state(database, HUMAN, rows.goal_id, State.TODO)
    assert codes(lambda: item_service.move_state(database, HUMAN, rows.project_id, State.DONE, evidence="e https://example.test/proof")) == ["permanent_cannot_close"]
    assert item_service.move_state(database, HUMAN, rows.waiting_task_id, State.DONE, evidence="e https://example.test/proof").item.state is State.DONE
    assert item_service.move_state(database, HUMAN, rows.project_id, State.DONE, evidence="e https://example.test/proof").item.state is State.DONE


def test_a_closed_row_below_is_not_an_open_row_and_a_hidden_one_is_not_read(database: DeckDatabase) -> None:
    rows, decision = standing_with_a_decision(database)
    with database.reading() as connection:
        assert [row.id for row in item_rows.open_rows_below(connection, rows.goal_id)] == [rows.project_id, rows.waiting_task_id, decision]
    item_service.move_state(database, HUMAN, decision, State.CANCELLED, reason="r")
    with database.reading() as connection:
        assert [row.id for row in item_rows.open_rows_below(connection, rows.project_id)] == [rows.waiting_task_id]
