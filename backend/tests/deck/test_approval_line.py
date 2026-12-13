"""The approval line through the service: what a tab may not start by itself is refused as `needs_approval:<field or move>` unless it
writes on the operator's words, a cancel is the asking side's (`not_the_requester`), a due day stays inside every deadline, and
everything the line leaves to the tab (progress, a due day inside the deadlines, tasks and subtasks of a project, the order of the
tasks, the words of a subtask, a new assignee) still goes through with no word of the operator's."""
from __future__ import annotations

import pytest

from backend.deck.refused import Refused
from backend.deck.rules.approval_line import Requester, has_grounds, requester_of
from backend.deck.service import item_service, label_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, State
from backend.tests.deck.builders import ESTIMATES, HUMAN, build_tree, goal, project, subtask, tab, task

ALPHA = tab("alpha", "tab-alpha")
BETA = tab("beta", "tab-beta")
ALPHA_SAID = ALPHA.with_operator_said("rename it, please")


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def cancel(database: DeckDatabase, writer, item_id: int):
    return item_service.move_state(database, writer, item_id, State.CANCELLED, reason="not needed")


def test_a_write_is_on_the_operators_word_when_it_is_the_operators_or_a_tab_carries_their_words() -> None:
    assert has_grounds(HUMAN) and has_grounds(ALPHA_SAID)
    assert not has_grounds(ALPHA) and not has_grounds(ALPHA.with_operator_said("   ")) and not has_grounds(ALPHA.with_operator_said(None))
    assert ALPHA.with_operator_said("  go  ").operator_said == "go"


def test_a_tab_makes_a_goal_or_a_project_only_on_the_operators_word_or_as_a_proposal(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.create_item(database, ALPHA, project(parent_id=ids["goal"]))) == ["needs_approval:make_project"]
    assert codes(lambda: item_service.create_item(database, ALPHA, goal(deadline=None))) == ["needs_approval:make_goal"]
    assert item_service.create_item(database, ALPHA, project(parent_id=ids["goal"], state=State.PROVISIONAL)).state is State.PROVISIONAL
    assert item_service.create_item(database, ALPHA_SAID, project(parent_id=ids["goal"])).state is State.TODO
    assert item_service.create_item(database, HUMAN, project(parent_id=ids["goal"])).state is State.TODO


def test_a_tab_changes_the_title_and_the_condition_of_a_goal_a_project_and_a_task_only_on_the_operators_word(database: DeckDatabase) -> None:
    ids = build_tree(database)
    for item_id in (ids["goal"], ids["project"], ids["task"]):
        assert codes(lambda: item_service.update_item(database, ALPHA, item_id, {"title": "other"})) == ["needs_approval:title"]
        assert codes(lambda: item_service.update_item(database, ALPHA, item_id, {"done_condition": "other"})) == ["needs_approval:done_condition"]
        assert item_service.update_item(database, ALPHA_SAID, item_id, {"title": "other"}).item.title == "other"
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["project"], {"deliverable": "other"})) == ["needs_approval:deliverable"]
    assert item_service.update_item(database, ALPHA, ids["project"], {"purpose": "other"}).item.purpose == "other"


def test_the_words_of_a_proposal_that_is_still_provisional_are_the_tabs_to_change(database: DeckDatabase) -> None:
    ids = build_tree(database)
    proposal = item_service.create_item(database, ALPHA, project(parent_id=ids["goal"], state=State.PROVISIONAL)).id
    assert item_service.update_item(database, ALPHA, proposal, {"title": "better", "deliverable": "a repo"}).item.title == "better"


def test_the_words_of_a_subtask_are_the_tabs_unless_the_operator_asked_for_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    own = item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"])).id
    assert item_service.update_item(database, BETA, own, {"title": "other", "done_condition": "other"}).item.title == "other"
    asked = item_service.create_item(database, ALPHA_SAID, subtask(parent_id=ids["task"])).id
    assert codes(lambda: item_service.update_item(database, ALPHA, asked, {"title": "other"})) == ["needs_approval:title"]
    by_the_operator = item_service.create_item(database, HUMAN, subtask(parent_id=ids["task"])).id
    assert codes(lambda: item_service.update_item(database, ALPHA, by_the_operator, {"done_condition": "x"})) == ["needs_approval:done_condition"]
    assert item_service.update_item(database, ALPHA_SAID, asked, {"title": "other"}).item.title == "other"


def test_a_tab_cancels_a_task_or_a_project_only_on_the_operators_word(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: cancel(database, ALPHA, ids["task"])) == ["needs_approval:cancel"]
    assert codes(lambda: cancel(database, ALPHA, ids["project"])) == ["needs_approval:cancel"]
    assert read_service.get_item(database, ids["task"]).state is State.TODO
    assert cancel(database, ALPHA_SAID, ids["task"]).item.state is State.CANCELLED
    assert cancel(database, HUMAN, ids["project"]).item.state is State.CANCELLED


def test_a_provisional_row_is_cancelled_by_a_tab_as_before(database: DeckDatabase) -> None:
    ids = build_tree(database)
    proposal = item_service.create_item(database, ALPHA, project(parent_id=ids["goal"], state=State.PROVISIONAL)).id
    assert cancel(database, BETA, proposal).item.state is State.CANCELLED


def test_a_subtask_is_cancelled_by_the_assignee_of_its_task_and_by_nobody_it_was_given_to(database: DeckDatabase) -> None:
    ids = build_tree(database)
    given = item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"], assignee="beta")).id
    assert codes(lambda: cancel(database, BETA, given)) == ["not_the_requester"]
    assert codes(lambda: cancel(database, tab("gamma"), given)) == ["not_the_requester"]
    assert cancel(database, ALPHA, given).item.state is State.CANCELLED


def test_a_subtask_the_operator_asked_for_is_cancelled_by_its_task_only_on_their_word(database: DeckDatabase) -> None:
    ids = build_tree(database)
    asked = item_service.create_item(database, HUMAN, subtask(parent_id=ids["task"])).id
    assert codes(lambda: cancel(database, ALPHA, asked)) == ["needs_approval:cancel"]
    assert cancel(database, ALPHA_SAID, asked).item.state is State.CANCELLED


def test_a_task_a_tab_was_given_is_returned_to_the_one_who_asked_not_cancelled(database: DeckDatabase) -> None:
    ids = build_tree(database)
    given = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], assignee="beta", **ESTIMATES)).id
    assert codes(lambda: cancel(database, BETA, given)) == ["not_the_requester"]
    assert codes(lambda: cancel(database, ALPHA, given)) == ["needs_approval:cancel"]
    item_service.update_item(database, BETA, given, {"assignee": "gamma"})
    assert codes(lambda: cancel(database, tab("gamma"), given)) == ["not_the_requester"]
    assert cancel(database, BETA.with_operator_said("the operator said to drop it"), given).item.state is State.CANCELLED


def test_the_record_keeps_the_tier_that_asked_and_the_words_it_wrote_on(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = item_service.create_item(database, ALPHA_SAID, task(parent_id=ids["project"], **ESTIMATES)).id
    created = read_service.events_of(database, made)[0]
    assert created.payload["by_tier"] == "alpha" and created.payload["operator_said"] == "rename it, please"
    assert requester_of(read_service.events_of(database, made)) == Requester(human=True)
    assert requester_of(read_service.events_of(database, ids["task"])) == Requester(human=False, tier="alpha")
    item_service.update_item(database, BETA, ids["task"], {"assignee": "beta"})
    assert requester_of(read_service.events_of(database, ids["task"])) == Requester(human=False, tier="beta")
    assert requester_of([]) is None


def test_a_tab_puts_the_goals_and_the_projects_of_a_goal_in_a_new_order_only_on_the_operators_word(database: DeckDatabase) -> None:
    ids = build_tree(database)
    other = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], title="second")).id
    assert codes(lambda: item_service.reorder_children(database, ALPHA, ids["goal"], [other, ids["project"]])) == ["needs_approval:reorder"]
    second_goal = item_service.create_item(database, HUMAN, goal()).id
    assert codes(lambda: item_service.reorder_children(database, ALPHA, None, [second_goal, ids["goal"]])) == ["needs_approval:reorder"]
    assert [row.id for row in item_service.reorder_children(database, ALPHA_SAID, ids["goal"], [other, ids["project"]])] == [other, ids["project"]]


def test_what_the_line_leaves_to_a_tab_goes_through_with_no_word_of_the_operators(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.update_item(database, ALPHA, ids["task"], {"next_step": "write it", "waiting_on": "the client", **ESTIMATES})
    item_service.update_item(database, ALPHA, ids["task"], {"due": "2026-12-21"})
    item_service.update_item(database, ALPHA, ids["task"], {"assignee": "beta"})
    label_service.add_label(database, ALPHA, ids["task"], "backend")
    assert item_service.start_item(database, ALPHA, ids["task"], "session-a").item.state is State.DOING
    assert item_service.move_state(database, ALPHA, ids["task"], State.WAITING).item.state is State.WAITING
    added = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="more", **ESTIMATES)).id
    sub = item_service.create_item(database, ALPHA, subtask(parent_id=added)).id
    assert item_service.update_item(database, ALPHA, sub, {"title": "new", "done_condition": "new"}).item.title == "new"
    order = [row.id for row in item_service.reorder_children(database, ALPHA, ids["project"], [added, ids["task"]])]
    assert order == [added, ids["task"]]
    assert cancel(database, ALPHA, sub).item.state is State.CANCELLED


def test_a_tab_keeps_a_due_day_inside_every_deadline_above_it_and_its_own(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.update_item(database, HUMAN, ids["goal"], {"deadline": "2026-12-25", "deadline_with": "the client"})
    item_service.update_item(database, HUMAN, ids["project"], {"due": "2026-12-20"})
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["project"], {"due": "2026-12-26"})) == ["due_after_parent_deadline"]
    assert item_service.update_item(database, ALPHA, ids["project"], {"due": "2026-12-25"}).item.due == "2026-12-25"
    item_service.update_item(database, ALPHA_SAID, ids["task"], {"deadline": "2026-12-22", "deadline_with": "the client"})
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], {"due": "2026-12-23"})) == ["due_after_deadline"]
    assert item_service.update_item(database, ALPHA, ids["task"], {"due": "2026-12-22"}).item.due == "2026-12-22"
    assert item_service.update_item(database, HUMAN, ids["project"], {"due": "2026-12-30"}).item.due == "2026-12-30"


def test_a_row_mended_from_an_outside_list_takes_the_titles_of_the_list(database: DeckDatabase) -> None:
    ids = build_tree(database)
    fields = {"level": "task", "parent_id": ids["project"], "title": "from the list", "assignee": "alpha", "done_condition": "x",
              "due": "2026-12-15", "state": "todo"}
    item_service.upsert_by_source(database, ALPHA, "vikunja", "1", fields)
    mended = item_service.upsert_by_source(database, ALPHA, "vikunja", "1", {**fields, "title": "renamed there", "state": "cancelled",
                                                                             "cancel_reason": "closed there"})
    assert (mended.item.title, mended.item.state) == ("renamed there", State.CANCELLED)
    assert [event.kind for event in read_service.events_of(database, mended.item.id)][-1] is EventKind.STATE_CHANGED
