"""A tab that puts a provisional row forward is asked for the fields the row is confirmed with, when it makes the row, when it mends it and when it puts
a change forward, so that the operator's confirming is not refused for a field the tab left empty. The operator's own provisional rows, the rows moved
from an outside list and the rows put back to provisional are not asked."""
from __future__ import annotations

import pytest

from backend.deck.doors.refusal import raise_refused
from backend.deck.item import Item
from backend.deck.proposal import ProposalWords
from backend.deck.refused import Refused
from backend.deck.service import item_service, proposal_service, read_service
from backend.deck.vocabulary import Level, State
from backend.tests.deck.builders import ESTIMATES, HUMAN, build_tree, emptied, goal, project, subtask, tab, task

ALPHA = tab("alpha", "tab-alpha")
WORDS = ProposalWords("why", "puts a project forward", "the operator asked", "last", "now", "then")


def codes_of(work) -> list[str]:
    with pytest.raises(Refused) as refused:
        work()
    return list(refused.value.codes)


def test_a_tab_cannot_put_a_provisional_project_forward_without_the_purpose_and_the_codes_name_every_field(database) -> None:
    ids = build_tree(database)
    bare = project(parent_id=ids["goal"], state=State.PROVISIONAL, purpose=None, deliverable=None)
    assert codes_of(lambda: item_service.make_item(database, ALPHA, bare, proposal="map", words=WORDS)) == ["missing_field:deliverable", "missing_field:purpose"]
    whole = project(parent_id=ids["goal"], state=State.PROVISIONAL)
    assert item_service.make_item(database, ALPHA, whole, proposal="map", words=WORDS).item.state is State.PROVISIONAL


def test_a_provisional_theme_is_asked_for_no_day_but_a_deadline_for_its_due(database) -> None:
    undated = Item(level=Level.GOAL, title="g", owner="alpha", done_condition="done", state=State.PROVISIONAL)
    assert item_service.create_item(database, ALPHA, undated).state is State.PROVISIONAL
    only_deadline = undated.with_changes(deadline="2099-12-31", deadline_with="me")
    assert "deadline_needs_due" in codes_of(lambda: item_service.create_item(database, ALPHA, only_deadline))


def test_the_operator_makes_a_provisional_row_with_none_of_them_and_a_row_moved_from_an_outside_list_is_not_asked(database) -> None:
    ids = build_tree(database)
    assert item_service.create_item(database, HUMAN, task(parent_id=ids["project"], state=State.PROVISIONAL, assignee=None, done_condition=None)).state is State.PROVISIONAL
    moved = item_service.upsert_by_source(database, ALPHA, "outside", "1", {"level": "task", "parent_id": ids["project"], "title": "moved"})
    assert moved.item.state is State.PROVISIONAL


def test_a_tab_mending_a_provisional_row_cannot_leave_a_field_empty_and_fills_them_in_one_call(database) -> None:
    ids = build_tree(database)
    row = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], state=State.PROVISIONAL)).id or 0
    emptied(database, row, "assignee", "done_condition")
    assert codes_of(lambda: item_service.update_item(database, ALPHA, row, {"title": "renamed"})) == ["missing_field:assignee", "missing_field:done_condition"]
    mended = item_service.update_item(database, ALPHA, row, {"assignee": "alpha", "done_condition": "x"})
    assert mended.item.assignee == "alpha"
    assert item_service.update_item(database, HUMAN, row, {"title": "by the operator"}).item.title == "by the operator"


def test_a_change_put_forward_is_refused_when_writing_it_would_leave_a_required_field_empty_or_a_deadline_without_a_due(database) -> None:
    ids = build_tree(database)
    assert codes_of(lambda: proposal_service.propose_change(database, ALPHA, ids["task"], {"done_condition": " "}, proposal="p", words=WORDS)) == ["missing_field:done_condition"]
    legacy = item_service.create_item(database, HUMAN, goal(due="2026-12-28")).id or 0
    item_service.update_item(database, HUMAN, legacy, {"deadline": "2026-12-31", "deadline_with": "me"})
    emptied(database, legacy, "due")
    assert "deadline_needs_due" in codes_of(lambda: proposal_service.propose_change(database, ALPHA, legacy, {"title": "renamed"}, proposal="p", words=WORDS))
    bundle, _ = proposal_service.propose_change(database, ALPHA, ids["task"], {"title": "renamed"}, proposal="p", words=WORDS)
    assert bundle.name == "p"


def test_a_task_put_under_a_task_is_refused_when_it_is_put_forward_and_when_it_is_decided(database) -> None:
    ids = build_tree(database)
    other_task = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="other task", **ESTIMATES)).id or 0
    assert codes_of(lambda: proposal_service.propose_change(database, ALPHA, ids["task"], {"parent_id": other_task}, proposal="p", words=WORDS)) == ["parent_must_be:project_or_goal_or_milestone"]
    bundle, entry = proposal_service.propose_change(database, ALPHA, ids["task"], {"parent_id": ids["project"] + 0, "title": "same place"}, proposal="p", words=WORDS)
    with database.transaction() as connection:
        from backend.deck.store import proposal_rows
        proposal_rows.replace_changes(connection, entry.id, {"parent_id": other_task})
    with pytest.raises(Refused) as refused:
        proposal_service.decide(database, HUMAN, bundle.id, book="personal")
    assert refused.value.codes == ["parent_must_be:project_or_goal_or_milestone"] and refused.value.rows["parent_must_be:project_or_goal_or_milestone"] == [f"personal#{ids['task']} 項目 {entry.id}"]


def test_a_row_is_not_put_under_a_parent_that_is_cancelled_or_done_and_the_decision_names_the_entry_that_was_overtaken(database) -> None:
    ids = build_tree(database)
    other = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], title="other")).id or 0
    moved = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="moves")).id or 0
    kept = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="renames")).id or 0
    bundle, entry = proposal_service.propose_change(database, ALPHA, moved, {"parent_id": other}, proposal="p", words=WORDS)
    proposal_service.propose_change(database, ALPHA, kept, {"title": "renamed"}, proposal="p")
    item_service.move_state(database, HUMAN, other, State.CANCELLED, reason="superseded")
    assert codes_of(lambda: proposal_service.propose_change(database, ALPHA, ids["task"], {"parent_id": other}, proposal="p")) == [f"parent_closed:{other}"]
    new_row = task(parent_id=other, title="under a closed one", state=State.PROVISIONAL)
    assert f"parent_closed:{other}" in codes_of(lambda: item_service.make_item(database, ALPHA, new_row, proposal="p", words=WORDS))
    with pytest.raises(Refused) as refused:
        proposal_service.decide(database, HUMAN, bundle.id, book="personal")
    assert refused.value.codes == [f"parent_closed:{other}"] and refused.value.rows[f"parent_closed:{other}"] == [f"personal#{moved} 項目 {entry.id}"]
    assert proposal_service.decide_entry(database, HUMAN, bundle.id, entry.id + 1, book="personal").settled == 1


def test_a_project_or_a_task_is_not_cancelled_over_rows_that_stay_open_and_the_refusal_numbers_them(database) -> None:
    ids = build_tree(database)
    sub = item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"])).id or 0
    assert codes_of(lambda: item_service.move_state(database, HUMAN, ids["project"], State.CANCELLED, reason="x")) == [f"open_row_below:{ids['task']}", f"open_row_below:{sub}"]
    assert codes_of(lambda: item_service.move_state(database, HUMAN, ids["task"], State.CANCELLED, reason="x")) == [f"open_row_below:{sub}"]
    item_service.move_state(database, HUMAN, sub, State.CANCELLED, reason="x")
    item_service.move_state(database, HUMAN, ids["task"], State.CANCELLED, reason="x")
    assert item_service.move_state(database, HUMAN, ids["project"], State.CANCELLED, reason="x").item.state is State.CANCELLED


def test_a_bundle_that_adds_a_provisional_project_with_its_tasks_is_taken_back_with_the_tasks_first(database) -> None:
    ids = build_tree(database)
    made = item_service.make_item(database, ALPHA, project(parent_id=ids["goal"], title="maybe", state=State.PROVISIONAL), proposal="plan", words=WORDS).item.id or 0
    tasks = [item_service.make_item(database, ALPHA, task(parent_id=made, title=f"t{n}", state=State.PROVISIONAL), proposal="plan").item.id for n in range(2)]
    (bundle, _), = proposal_service.live_proposals(database)
    assert proposal_service.withdraw(database, ALPHA, bundle.id) == 3
    assert {read_service.get_item(database, row).state for row in (made, *tasks)} == {State.CANCELLED}


def test_the_refusal_to_a_tab_says_which_option_fills_each_field(database) -> None:
    ids = build_tree(database)
    bare = project(parent_id=ids["goal"], state=State.PROVISIONAL, purpose=None)
    with pytest.raises(Refused) as refused:
        item_service.create_item(database, ALPHA, bare)
    with pytest.raises(Exception) as raised:
        raise_refused(refused.value)
    message = raised.value.detail["message"]
    assert "--purpose <何のためかの 1 文>" in message and "同じ呼びに足して" in message
