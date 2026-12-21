"""The approval line through the service, in the three boxes of the decision line. Box 1 goes through with nothing said (progress, a due
day inside every deadline, tasks and subtasks of a project, the order of tasks, the words of a subtask, a new assignee). Box 2 goes
through and its line of the record is marked `review` for the operator to see (the title, the done condition and the deliverable of a
task or a project, a cancel of a task or a project, the order of a goal's projects). Box 3 is refused as
`needs_approval:<field or move>` unless the write carries the operator's words (a deadline; the title, condition and cancel of a row the
operator asked for or made; a goal or a project made, a goal's words and the order of the goals). A cancel is the asking side's (`not_the_requester`)."""
from __future__ import annotations

import pytest

from backend.deck.refused import Refused
from backend.deck.rules.approval_line import Requester, has_grounds, requester_of
from backend.deck.service import item_service, label_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, State
from backend.tests.deck.builders import ESTIMATES, HUMAN, build_tree, goal, project, subtask, tab, tab_project, task

ALPHA = tab("alpha", "tab-alpha")
BETA = tab("beta", "tab-beta")
ALPHA_SAID = ALPHA.with_operator_said("rename it, please")


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def cancel(database: DeckDatabase, writer, item_id: int):
    return item_service.move_state(database, writer, item_id, State.CANCELLED, reason="not needed")


def told(database: DeckDatabase, item_id: int) -> list[tuple[EventKind, dict]]:
    """The lines of the record of the row that are marked for the operator."""
    return [(event.kind, event.payload) for event in read_service.events_of(database, item_id) if event.payload.get("review") is True]


def tabs_project(database: DeckDatabase, ids: dict, **changes) -> int:
    """A project a tab put forward under the goal and the operator confirmed: the tab is the one who asked for it, not the operator."""
    return tab_project(database, ALPHA, parent_id=ids["goal"], title="tab's project", **changes)


def test_a_write_is_on_the_operators_word_when_it_is_the_operators_or_a_tab_carries_their_words() -> None:
    assert has_grounds(HUMAN) and has_grounds(ALPHA_SAID)
    assert not has_grounds(ALPHA) and not has_grounds(ALPHA.with_operator_said("   ")) and not has_grounds(ALPHA.with_operator_said(None))
    assert ALPHA.with_operator_said("  go  ").operator_said == "go"
    assert has_grounds(ALPHA.with_operator_said("go")) and not ALPHA.with_operator_said("go").answers_human_row
    quote = ALPHA.with_operator_said("go", quoted=True)
    assert has_grounds(quote) and quote.answers_human_row


def test_a_tab_makes_neither_a_goal_nor_a_project_without_the_operators_word_but_may_put_one_forward(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.create_item(database, ALPHA, goal(deadline=None))) == ["needs_approval:make_goal"]
    assert codes(lambda: item_service.create_item(database, ALPHA, project(parent_id=ids["goal"]))) == ["needs_approval:make_project"]
    assert item_service.create_item(database, ALPHA, goal(deadline=None, state=State.PROVISIONAL)).state is State.PROVISIONAL
    assert item_service.create_item(database, ALPHA_SAID, goal(deadline=None)).state is State.TODO
    for writer in (ALPHA_SAID, HUMAN):
        assert told(database, item_service.create_item(database, writer, project(parent_id=ids["goal"])).id) == []
    proposal = item_service.create_item(database, ALPHA, project(parent_id=ids["goal"], state=State.PROVISIONAL)).id
    assert told(database, proposal) == []


def test_the_title_and_the_condition_of_a_task_and_a_project_a_tab_made_go_in_and_are_told(database: DeckDatabase) -> None:
    ids = build_tree(database)
    mine = tabs_project(database, ids)
    for item_id in (ids["task"], mine):
        item_service.update_item(database, ALPHA, item_id, {"title": "other", "done_condition": "other", "purpose": "so that the team can ship it"})
        lines = [(kind, payload) for kind, payload in told(database, item_id) if kind is EventKind.FIELDS_CHANGED]
        assert sorted(next(iter(payload.keys() - {"review"})) for _, payload in lines) == ["done_condition", "title"]
        assert item_service.update_item(database, ALPHA_SAID, item_id, {"title": "again"}).item.title == "again"
        assert len(told(database, item_id)) == len(lines)
    assert item_service.update_item(database, ALPHA, mine, {"deliverable": "a new repo"}).item.deliverable == "a new repo"
    assert told(database, mine)[-1] == (EventKind.FIELDS_CHANGED, {"deliverable": {"from": "a repo", "to": "a new repo"}, "review": True})


def test_the_words_of_a_goal_and_of_a_row_the_operator_made_or_asked_for_wait_for_their_word(database: DeckDatabase) -> None:
    ids = build_tree(database)
    asked_task = item_service.create_item(database, ALPHA_SAID, task(parent_id=ids["project"], title="asked", **ESTIMATES)).id
    asked_sub = item_service.create_item(database, HUMAN, subtask(parent_id=ids["task"])).id
    for item_id in (ids["goal"], ids["project"], asked_task, asked_sub):
        assert codes(lambda: item_service.update_item(database, ALPHA, item_id, {"title": "other"})) == ["needs_approval:title"]
        assert codes(lambda: item_service.update_item(database, ALPHA, item_id, {"done_condition": "other"})) == ["needs_approval:done_condition"]
        assert item_service.update_item(database, ALPHA_SAID, item_id, {"title": "other"}).item.title == "other"
        assert told(database, item_id) == []
    assert item_service.update_item(database, ALPHA, ids["project"], {"deliverable": "a new repo"}).item.deliverable == "a new repo"
    assert [kind for kind, _ in told(database, ids["project"])] == [EventKind.FIELDS_CHANGED]


def test_the_words_of_a_proposal_that_is_still_provisional_and_of_a_subtask_are_the_tabs_to_change_without_a_mark(database: DeckDatabase) -> None:
    ids = build_tree(database)
    proposal = item_service.create_item(database, ALPHA, project(parent_id=ids["goal"], state=State.PROVISIONAL)).id
    assert item_service.update_item(database, ALPHA, proposal, {"title": "better", "deliverable": "a repo"}).item.title == "better"
    own = item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"])).id
    assert item_service.update_item(database, BETA, own, {"title": "other", "done_condition": "other"}).item.title == "other"
    assert told(database, proposal) == [] and told(database, own) == []


def test_a_tab_cancels_a_task_or_a_project_it_asked_for_on_its_own_and_the_operator_is_told(database: DeckDatabase) -> None:
    ids = build_tree(database)
    mine = tabs_project(database, ids)
    for item_id in (ids["task"], mine):
        assert cancel(database, ALPHA, item_id).item.state is State.CANCELLED
        assert told(database, item_id)[-1] == (EventKind.STATE_CHANGED, {"from": "todo", "to": "cancelled", "reason": "not needed", "review": True})


def test_a_cancel_of_a_row_the_operator_asked_for_or_made_waits_for_their_word(database: DeckDatabase) -> None:
    ids = build_tree(database)
    asked = item_service.create_item(database, ALPHA_SAID, task(parent_id=ids["project"], **ESTIMATES)).id
    asked_sub = item_service.create_item(database, HUMAN, subtask(parent_id=ids["task"])).id
    for item_id in (ids["project"], asked, asked_sub):
        assert codes(lambda: cancel(database, ALPHA, item_id)) == ["needs_approval:cancel"]
        assert read_service.get_item(database, item_id).state is not State.CANCELLED
    assert cancel(database, ALPHA_SAID, asked).item.state is State.CANCELLED
    assert codes(lambda: cancel(database, HUMAN, ids["project"])) == sorted(f"open_row_below:{row}" for row in (ids["task"], asked_sub))
    for below in (asked_sub, ids["task"]):
        assert cancel(database, HUMAN, below).item.state is State.CANCELLED
    assert cancel(database, HUMAN, ids["project"]).item.state is State.CANCELLED
    assert told(database, asked) == [] and told(database, ids["project"]) == []


def test_a_provisional_row_is_cancelled_by_a_tab_as_before_and_with_no_mark(database: DeckDatabase) -> None:
    ids = build_tree(database)
    proposal = item_service.create_item(database, ALPHA, project(parent_id=ids["goal"], state=State.PROVISIONAL)).id
    assert cancel(database, BETA, proposal).item.state is State.CANCELLED
    assert told(database, proposal) == []


def test_a_subtask_is_cancelled_by_the_assignee_of_its_task_and_by_nobody_it_was_given_to(database: DeckDatabase) -> None:
    ids = build_tree(database)
    given = item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"], assignee="beta")).id
    assert codes(lambda: cancel(database, BETA, given)) == ["not_the_requester"]
    assert codes(lambda: cancel(database, tab("gamma"), given)) == ["not_the_requester"]
    assert cancel(database, ALPHA, given).item.state is State.CANCELLED
    assert told(database, given) == []


def test_a_task_a_tab_was_given_is_returned_to_the_one_who_asked_not_cancelled(database: DeckDatabase) -> None:
    ids = build_tree(database)
    given = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], assignee="beta", **ESTIMATES)).id
    assert codes(lambda: cancel(database, BETA, given)) == ["not_the_requester"]
    item_service.update_item(database, BETA, given, {"assignee": "gamma"})
    assert codes(lambda: cancel(database, tab("gamma"), given)) == ["not_the_requester"]
    assert cancel(database, BETA.with_operator_said("the operator said to drop it"), given).item.state is State.CANCELLED
    assert told(database, given) == []


def test_a_task_a_tab_asked_for_may_be_cancelled_by_that_tab_on_its_own(database: DeckDatabase) -> None:
    ids = build_tree(database)
    given = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], assignee="beta", **ESTIMATES)).id
    assert cancel(database, ALPHA, given).item.state is State.CANCELLED
    assert [kind for kind, _ in told(database, given)] == [EventKind.STATE_CHANGED]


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


def test_the_order_of_the_goals_waits_for_the_operators_word_and_the_order_of_a_goals_projects_goes_in_and_is_told(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second_goal = item_service.create_item(database, HUMAN, goal()).id
    assert codes(lambda: item_service.reorder_children(database, ALPHA, None, [second_goal, ids["goal"]])) == ["needs_approval:reorder"]
    assert [row.id for row in item_service.reorder_children(database, ALPHA_SAID, None, [second_goal, ids["goal"]])] == [second_goal, ids["goal"]]
    other = tabs_project(database, ids)
    assert [row.id for row in item_service.reorder_children(database, ALPHA, ids["goal"], [other, ids["project"]])] == [other, ids["project"]]
    assert [kind for kind, _ in told(database, other)] == [EventKind.REORDERED]
    assert {kind for kind, _ in told(database, ids["project"])} == {EventKind.REORDERED}
    assert told(database, second_goal) == [] and told(database, ids["goal"]) == []


def test_what_the_line_leaves_to_a_tab_goes_through_with_nothing_said_and_no_mark(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.update_item(database, ALPHA, ids["task"], {"next_step": "write it", "waiting_on": "the client", "next_check": "2026-12-23", **ESTIMATES})
    item_service.update_item(database, ALPHA, ids["task"], {"due": "2026-12-21"})
    item_service.update_item(database, ALPHA, ids["task"], {"assignee": "beta"})
    label_service.add_to_list(database, ALPHA, "backend", "work on the backend")
    label_service.add_label(database, ALPHA, ids["task"], "backend")
    assert item_service.start_item(database, ALPHA, ids["task"], "session-a").item.state is State.DOING
    assert item_service.move_state(database, ALPHA, ids["task"], State.WAITING).item.state is State.WAITING
    added = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="more", **ESTIMATES)).id
    sub = item_service.create_item(database, ALPHA, subtask(parent_id=added)).id
    assert item_service.update_item(database, ALPHA, sub, {"title": "new", "done_condition": "new"}).item.title == "new"
    order = [row.id for row in item_service.reorder_children(database, ALPHA, ids["project"], [added, ids["task"]])]
    assert order == [added, ids["task"]]
    assert cancel(database, ALPHA, sub).item.state is State.CANCELLED
    assert [told(database, item_id) for item_id in (ids["task"], added, sub)] == [[], [], []]


def test_a_tab_keeps_a_due_day_inside_every_deadline_above_it_and_its_own(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.update_item(database, HUMAN, ids["goal"], {"deadline": "2026-12-25", "deadline_with": "the client"})
    item_service.update_item(database, HUMAN, ids["project"], {"due": "2026-12-20"})
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["project"], {"due": "2026-12-26"})) == ["due_after_parent_deadline"]
    assert item_service.update_item(database, ALPHA, ids["project"], {"due": "2026-12-25"}).item.due == "2026-12-25"
    item_service.update_item(database, ALPHA_SAID, ids["task"], {"deadline": "2026-12-22", "deadline_with": "the client"})
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], {"due": "2026-12-23"})) == ["due_after_deadline"]
    assert item_service.update_item(database, ALPHA, ids["task"], {"due": "2026-12-22"}).item.due == "2026-12-22"
    assert codes(lambda: item_service.update_item(database, HUMAN, ids["project"], {"due": "2026-12-30"})) == ["due_after_parent_deadline"]


def test_a_row_mended_from_an_outside_list_takes_the_titles_of_the_list_and_is_not_told(database: DeckDatabase) -> None:
    ids = build_tree(database)
    fields = {"level": "task", "parent_id": ids["project"], "title": "from the list", "assignee": "alpha", "done_condition": "x",
              "start_planned": "2026-12-08", "due": "2026-12-15", "state": "todo"}
    made = item_service.upsert_by_source(database, ALPHA, "vikunja", "1", fields)
    mended = item_service.upsert_by_source(database, ALPHA, "vikunja", "1", {**fields, "title": "renamed there", "state": "cancelled",
                                                                             "cancel_reason": "closed there"})
    assert (mended.item.title, mended.item.state) == ("renamed there", State.CANCELLED)
    assert [event.kind for event in read_service.events_of(database, mended.item.id)][-1] is EventKind.STATE_CHANGED
    assert told(database, made.item.id) == []
