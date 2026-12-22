"""Making a row, changing its fields, putting siblings in order, and mending the row of an outside list: what is kept, what
the record says, and that a refused write changes nothing."""
from __future__ import annotations

import pytest

from backend.deck.refused import Refused
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, EventKind, Health, State, WriterKind
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, build_tree, goal, project, subtask, tab, task

ALPHA = tab("alpha", "tab-alpha")
ALPHA_SAID = ALPHA.with_operator_said("rename it")


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def record(database: DeckDatabase, item_id: int):
    return [(event.kind, event.payload) for event in read_service.events_of(database, item_id)]


def test_a_row_is_made_at_the_end_of_its_siblings_with_its_times_and_one_line_of_the_record(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="second"))
    assert (second.position, second.state, second.created_at == second.updated_at) == (1, State.TODO, True)
    events = read_service.events_of(database, second.id)
    assert [(e.kind, e.writer_kind, e.writer_id) for e in events] == [(EventKind.CREATED, WriterKind.TAB, "tab-alpha")]
    assert events[0].payload["title"] == "second"


def test_the_goals_have_their_own_positions(database: DeckDatabase) -> None:
    first = item_service.create_item(database, HUMAN, goal())
    assert item_service.create_item(database, HUMAN, goal()).position == first.position + 1


def test_a_row_without_what_its_level_needs_is_refused_whole_with_every_fault_named(database: DeckDatabase) -> None:
    ids = build_tree(database)
    bare = task(parent_id=ids["project"], assignee=None, done_condition=None, due="x")
    assert codes(lambda: item_service.create_item(database, ALPHA, bare)) == [
        "invalid_date:due", "missing_field:assignee", "missing_field:done_condition"]
    assert len(read_service.list_items(database)) == 3


def test_a_row_cannot_be_made_closed_or_standing_or_with_an_answer_a_tab_wrote_for_a_human(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert "create_state_not_allowed" in codes(lambda: item_service.create_item(
        database, ALPHA, task(parent_id=ids["project"], state=State.DONE, done_evidence="x")))
    assert codes(lambda: item_service.create_item(
        database, ALPHA, task(parent_id=ids["project"], permanent_key="task:waiting:x"))) == ["permanent_key_not_allowed"]
    assert codes(lambda: item_service.create_item(
        database, ALPHA, subtask(parent_id=ids["task"], needs_human=True, answer="yes"))) == ["human_answer_required"]


def test_a_tab_puts_a_goal_forward_as_provisional_and_makes_it_outright_only_on_the_operators_word(database: DeckDatabase) -> None:
    assert codes(lambda: item_service.create_item(database, ALPHA, goal())) == ["needs_approval:deadline", "needs_approval:make_goal"]
    goal_fields = {"level": "goal", "title": "g", "owner": "alpha", "due": "2026-12-31", "done_condition": "x"}
    assert codes(lambda: item_service.upsert_by_source(
        database, ALPHA, "list", "1", {**goal_fields, "state": "todo"})) == ["needs_approval:make_goal"]
    assert item_service.create_item(database, ALPHA_SAID, goal()).state is State.TODO
    assert item_service.upsert_by_source(database, ALPHA, "list", "1", goal_fields).item.state is State.PROVISIONAL
    assert item_service.create_item(database, ALPHA, goal(state=State.PROVISIONAL)).state is State.PROVISIONAL
    assert item_service.create_item(database, HUMAN, goal()).state is State.TODO


def test_a_row_under_a_parent_that_is_not_there_is_refused_as_not_found(database: DeckDatabase) -> None:
    assert codes(lambda: item_service.create_item(database, ALPHA, task(parent_id=77))) == ["not_found:parent"]


def test_a_row_under_a_parent_of_the_wrong_level_is_still_refused_by_the_level(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.create_item(database, ALPHA, task(parent_id=ids["task"]))) == ["parent_must_be:project_or_goal_or_milestone"]


def test_changing_a_field_writes_it_and_adds_one_line_for_it_with_the_old_and_the_new(database: DeckDatabase) -> None:
    ids = build_tree(database)
    result = item_service.update_item(database, ALPHA_SAID, ids["task"], {"title": "renamed"})
    assert result.item.title == "renamed" and result.notices == ()
    assert record(database, ids["task"])[-1] == (EventKind.FIELDS_CHANGED, {"title": {"from": "task", "to": "renamed"}})
    assert read_service.get_item(database, ids["task"]).title == "renamed"


def test_each_changed_field_is_a_line_of_the_kind_that_belongs_to_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.update_item(database, ALPHA, ids["task"], {
        "assignee": "beta", "estimate_hours": 4.0, "actual_hours": 2.0, "due": "2026-12-19", "done_evidence": "pr 1", "waiting_on": "x", "next_check": "2026-12-23"})
    kinds = sorted(kind.value for kind, _ in record(database, ids["task"])[1:])
    assert kinds == sorted(["assignee_changed", "estimate_changed", "actual_changed", "dates_changed", "dates_changed", "evidence_changed",
                            "fields_changed"])


def test_a_write_that_changes_nothing_adds_nothing(database: DeckDatabase) -> None:
    ids = build_tree(database)
    before = (read_service.get_item(database, ids["task"]), len(read_service.events_of(database)))
    item_service.update_item(database, ALPHA, ids["task"], {"title": "task", "candidates": []})
    assert (read_service.get_item(database, ids["task"]), len(read_service.events_of(database))) == before


def test_the_level_the_parent_the_state_and_the_position_do_not_change_by_update(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], {
        "level": "subtask", "parent_id": 1, "state": "done", "position": 3, "created_at": "x"})) == [
        "field_not_editable:level", "field_not_editable:parent_id", "field_not_editable:state", "field_not_editable:position",
        "field_not_editable:created_at"]


def test_a_change_that_leaves_a_row_unsound_is_refused_and_nothing_is_written(database: DeckDatabase) -> None:
    ids = build_tree(database)
    count = len(read_service.events_of(database))
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], {"assignee": None, "due": "soon"})) == [
        "invalid_date:due", "missing_field:assignee"]
    assert read_service.get_item(database, ids["task"]).assignee == "alpha"
    assert len(read_service.events_of(database)) == count


def test_a_health_is_read_from_its_text_and_a_wrong_word_is_refused(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert item_service.update_item(database, ALPHA, ids["project"], {"health": "at_risk"}).item.health is Health.AT_RISK
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["project"], {"health": "fine"}))[0].startswith("invalid_value")
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], {"health": "late"})) == ["health_only_goal_or_project"]


def test_a_row_that_is_not_there_is_refused(database: DeckDatabase) -> None:
    assert codes(lambda: item_service.update_item(database, ALPHA, 99, {"title": "x"})) == ["not_found"]
    assert codes(lambda: item_service.move_state(database, ALPHA, 99, State.DOING)) == ["not_found"]


def test_a_tab_cannot_write_the_answer_of_a_row_that_needs_a_human_or_take_the_flag_off(database: DeckDatabase) -> None:
    ids = build_tree(database)
    question = item_service.create_item(database, ALPHA, subtask(
        parent_id=ids["task"], assignee=OPERATOR, due="2026-12-14", recommendation="a", candidates=("a", "b"), needs_human=True)).id
    assert codes(lambda: item_service.update_item(database, ALPHA, question, {"answer": "a"})) == ["human_answer_required"]
    assert codes(lambda: item_service.update_item(database, ALPHA, question, {"needs_human": False})) == ["human_only:needs_human"]
    assert item_service.update_item(database, HUMAN, question, {"answer": "a"}).item.answer == "a"


def test_an_answer_that_goes_in_names_the_tab_that_holds_the_question(database: DeckDatabase) -> None:
    ids = build_tree(database)
    question = item_service.create_item(database, ALPHA, subtask(
        parent_id=ids["task"], assignee=OPERATOR, due="2026-12-14", recommendation="a", candidates=("a", "b"),
        counterpart_tab="tab-fork")).id
    notices = item_service.update_item(database, HUMAN, question, {"answer": "b"}).notices
    assert [(n.kind.value, n.to, n.item_id, n.detail) for n in notices] == [("answered", "tab-fork", question, "b")]
    assert item_service.update_item(database, HUMAN, question, {"answer": "b"}).notices == ()


def test_without_a_counterpart_tab_the_notice_goes_to_the_assignee_of_the_task_above(database: DeckDatabase) -> None:
    ids = build_tree(database)
    question = item_service.create_item(database, ALPHA, subtask(
        parent_id=ids["task"], assignee=OPERATOR, due="2026-12-14", recommendation="a", candidates=("a",))).id
    assert [n.to for n in item_service.update_item(database, HUMAN, question, {"answer": "a"}).notices] == ["alpha"]


def test_reordering_puts_the_siblings_in_the_order_given_and_records_the_ones_that_moved(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="b")).id
    third = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="c")).id
    rows = item_service.reorder_children(database, ALPHA, ids["project"], [third, ids["task"], second])
    assert [row.id for row in rows] == [third, ids["task"], second] and [row.position for row in rows] == [0, 1, 2]
    assert record(database, third)[-1] == (EventKind.REORDERED, {"from": 2, "to": 0})
    assert record(database, ids["task"])[-1] == (EventKind.REORDERED, {"from": 0, "to": 1})
    assert record(database, second)[-1] == (EventKind.REORDERED, {"from": 1, "to": 2})


def test_the_goals_are_put_in_order_under_no_parent(database: DeckDatabase) -> None:
    first = item_service.create_item(database, HUMAN, goal()).id
    second = item_service.create_item(database, HUMAN, goal()).id
    assert [row.id for row in item_service.reorder_children(database, HUMAN, None, [second, first])] == [second, first]


def test_an_order_that_misses_or_adds_a_row_is_refused(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.reorder_children(database, ALPHA, ids["project"], [])) == ["not_exactly_the_children"]
    assert codes(lambda: item_service.reorder_children(database, ALPHA, ids["project"], [ids["task"], ids["goal"]])) == [
        "not_exactly_the_children"]
    assert codes(lambda: item_service.reorder_children(database, ALPHA, ids["project"], [ids["task"], ids["task"]])) == [
        "not_exactly_the_children"]


def source_fields(parent: int, **more) -> dict:
    return {"level": "task", "parent_id": parent, "title": "from the list", "assignee": "alpha", "done_condition": "listed done",
            "start_planned": "2026-12-08", "due": "2026-12-15", "state": "todo", **more}


def test_a_row_of_an_outside_list_is_made_when_there_is_none_with_that_key(database: DeckDatabase) -> None:
    ids = build_tree(database)
    result = item_service.upsert_by_source(database, ALPHA, "vikunja", "42", source_fields(ids["project"]))
    assert result.created and (result.item.source_name, result.item.source_id) == ("vikunja", "42")
    assert [kind for kind, _ in record(database, result.item.id)] == [EventKind.CREATED]


def test_an_outside_row_made_with_no_state_is_provisional_and_one_that_is_there_keeps_its_state(database: DeckDatabase) -> None:
    ids = build_tree(database)
    fields = {"level": "subtask", "parent_id": ids["task"], "title": "asked there", "assignee": OPERATOR, "done_condition": "answered"}
    made = item_service.upsert_by_source(database, ALPHA, "vikunja", "7", fields).item
    assert made.state is State.PROVISIONAL and not made.recommendation and not made.candidates and made.due is None
    assert item_service.upsert_by_source(database, ALPHA, "vikunja", "7", {**fields, "title": "again"}).item.state is State.PROVISIONAL
    confirmed = {**fields, "state": "todo", "recommendation": "yes", "candidates": ["yes", "no"], "due": "2026-12-14",
                 "counterpart_tab": "tab-alpha"}
    assert item_service.upsert_by_source(database, HUMAN, "vikunja", "7", confirmed).item.state is State.TODO
    mended = item_service.upsert_by_source(database, ALPHA, "vikunja", "7", {**fields, "title": "asked there again"}).item
    assert mended.state is State.TODO and mended.title == "asked there again"


def test_the_same_key_mends_the_row_and_adds_one_line_for_each_field_that_changed(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = item_service.upsert_by_source(database, ALPHA, "vikunja", "42", source_fields(ids["project"])).item
    result = item_service.upsert_by_source(
        database, ALPHA, "vikunja", "42", source_fields(ids["project"], title="renamed", due="2026-12-20", assignee="beta"))
    assert not result.created and result.item.id == made.id
    assert sorted(kind.value for kind, _ in record(database, made.id)[1:]) == ["assignee_changed", "dates_changed", "fields_changed"]
    assert len(read_service.list_items(database)) == 4


def test_the_same_key_with_nothing_new_adds_nothing(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.upsert_by_source(database, ALPHA, "vikunja", "42", source_fields(ids["project"]))
    count = len(read_service.events_of(database))
    assert not item_service.upsert_by_source(database, ALPHA, "vikunja", "42", source_fields(ids["project"])).created
    assert len(read_service.events_of(database)) == count


def test_a_key_is_one_row_for_the_source_name_and_the_id_together(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first = item_service.upsert_by_source(database, ALPHA, "vikunja", "42", source_fields(ids["project"])).item.id
    assert item_service.upsert_by_source(database, ALPHA, "other", "42", source_fields(ids["project"])).item.id != first
    assert item_service.upsert_by_source(database, ALPHA, "vikunja", "43", source_fields(ids["project"])).item.id != first


def test_the_state_of_the_outside_row_moves_the_row_by_the_rules(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.upsert_by_source(database, ALPHA, "vikunja", "42", source_fields(ids["project"]))
    done = item_service.upsert_by_source(database, ALPHA, "vikunja", "42", source_fields(
        ids["project"], state="done", done_evidence="closed there", **ACTUALS))
    assert done.item.state is State.DONE and done.item.done_evidence == "closed there"
    reopened = item_service.upsert_by_source(database, ALPHA, "vikunja", "42", source_fields(
        ids["project"], state="doing", **ESTIMATES))
    assert reopened.item.state is State.DOING


def test_a_state_of_the_outside_row_that_the_rules_refuse_is_refused_and_the_fields_with_it_are_not_kept(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.upsert_by_source(database, ALPHA, "vikunja", "42", source_fields(ids["project"]))
    assert codes(lambda: item_service.upsert_by_source(
        database, ALPHA, "vikunja", "42", source_fields(ids["project"], title="renamed", state="done", **ACTUALS))) == ["evidence_required"]
    assert read_service.list_items(database)[-1].title == "from the list"


def test_the_level_and_the_parent_of_a_row_that_is_there_cannot_change_by_the_key(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.upsert_by_source(database, ALPHA, "vikunja", "42", source_fields(ids["project"]))
    assert codes(lambda: item_service.upsert_by_source(
        database, ALPHA, "vikunja", "42", {**source_fields(ids["project"]), "level": "subtask"})) == ["field_not_editable:level"]


def test_a_source_key_needs_both_parts_and_may_not_be_among_the_fields(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.upsert_by_source(database, ALPHA, "", "42", source_fields(ids["project"]))) == [
        "source_needs_name_and_id"]
    assert codes(lambda: item_service.upsert_by_source(
        database, ALPHA, "v", "1", {**source_fields(ids["project"]), "source_id": "2", "bogus": 1})) == [
        "field_not_allowed:source_id", "field_not_allowed:bogus"]


def test_a_new_row_of_a_source_that_is_not_sound_is_refused_and_not_kept(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.upsert_by_source(
        database, ALPHA, "vikunja", "9", {"level": "task", "parent_id": ids["project"], "title": "t", "state": "todo"})) == [
        "missing_field:assignee", "missing_field:done_condition", "missing_field:due", "missing_field:start_planned"]
    assert len(read_service.list_items(database)) == 3


def test_a_row_made_with_a_time_keeps_that_time_for_the_row_and_its_line_of_the_record(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="old"), at="2026-11-03T10:00:00+09:00")
    assert made.created_at == made.updated_at == "2026-11-03T01:00:00+00:00"
    assert read_service.events_of(database, made.id)[0].at == "2026-11-03T01:00:00+00:00"


def test_a_change_with_a_time_stamps_the_row_and_its_lines_with_it_and_without_one_the_clock_does(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.update_item(database, ALPHA_SAID, ids["task"], {"title": "b"}, at="2026-11-04T00:00:00+00:00")
    assert read_service.events_of(database, ids["task"])[-1].at == "2026-11-04T00:00:00+00:00"
    assert read_service.get_item(database, ids["task"]).updated_at == "2026-11-04T00:00:00+00:00"
    item_service.update_item(database, ALPHA_SAID, ids["task"], {"title": "c"})
    assert read_service.events_of(database, ids["task"])[-1].at.startswith("2026-12-01T")


def test_a_time_that_does_not_parse_is_refused_before_anything_is_written(database: DeckDatabase) -> None:
    ids = build_tree(database)
    count = len(read_service.events_of(database))
    for call in (
        lambda: item_service.create_item(database, ALPHA, task(parent_id=ids["project"]), at="yesterday"),
        lambda: item_service.update_item(database, ALPHA, ids["task"], {"title": "x"}, at="2026-13-01"),
        lambda: item_service.move_state(database, ALPHA, ids["task"], State.DOING, at="soon"),
        lambda: item_service.reorder_children(database, ALPHA, ids["project"], [ids["task"]], at="?"),
    ):
        assert codes(call) == ["invalid_time"]
    assert len(read_service.events_of(database)) == count


def test_a_row_of_a_source_made_and_mended_with_a_time_keeps_the_day_it_was_written_there(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = item_service.upsert_by_source(database, ALPHA, "vikunja", "7", source_fields(ids["project"]), at="2026-10-01T00:00:00+00:00")
    assert made.item.created_at == "2026-10-01T00:00:00+00:00"
    mended = item_service.upsert_by_source(database, ALPHA, "vikunja", "7", source_fields(ids["project"], title="n"),
                                           at="2026-10-02T00:00:00+00:00")
    assert mended.item.created_at == "2026-10-01T00:00:00+00:00" and mended.item.updated_at == "2026-10-02T00:00:00+00:00"


def test_a_tab_makes_a_row_with_a_deadline_only_when_it_names_whom_it_was_promised_to(database: DeckDatabase) -> None:
    ids = build_tree(database)
    unnamed = task(parent_id=ids["project"], deadline="2026-12-20", due="2026-12-19")
    assert codes(lambda: item_service.create_item(database, ALPHA_SAID, unnamed)) == ["deadline_with_required"]
    named = item_service.create_item(database, ALPHA_SAID, unnamed.with_changes(deadline_with="the client"))
    assert (named.deadline, named.deadline_with) == ("2026-12-20", "the client")


def test_a_tab_puts_moves_and_removes_a_deadline_only_on_the_operators_word_and_a_human_always(database: DeckDatabase) -> None:
    ids = build_tree(database)
    put = {"deadline": "2026-12-20", "due": "2026-12-19", "deadline_with": "the client"}
    before = record(database, ids["task"])
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], put)) == ["needs_approval:deadline"]
    assert read_service.get_item(database, ids["task"]).deadline is None and record(database, ids["task"]) == before
    assert codes(lambda: item_service.update_item(database, ALPHA_SAID, ids["task"], {"deadline": "2026-12-20", "due": "2026-12-19"})) == [
        "deadline_with_required"]
    item_service.update_item(database, ALPHA_SAID, ids["task"], put)
    before = record(database, ids["task"])
    for changes in ({"deadline": "2026-12-25"}, {"deadline": None}):
        assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], changes)) == ["needs_approval:deadline"]
    assert read_service.get_item(database, ids["task"]).deadline == "2026-12-20" and record(database, ids["task"]) == before
    moved = item_service.update_item(database, HUMAN, ids["task"], {"deadline": "2026-12-25", "due": "2026-12-24"})
    assert moved.item.deadline == "2026-12-25"
    assert item_service.update_item(database, HUMAN, ids["task"], {"deadline": None}).item.deadline is None


def test_a_row_made_before_the_rule_with_a_deadline_and_nobody_named_is_mended_until_its_deadline_is_touched(database: DeckDatabase) -> None:
    ids = build_tree(database)
    with database.transaction() as connection:
        connection.execute("UPDATE items SET deadline = '2026-12-20', due = '2026-12-19' WHERE id = ?", (ids["task"],))
    assert item_service.update_item(database, ALPHA, ids["task"], {"next_step": "write it"}).item.next_step == "write it"
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], {"deadline": "2026-12-22"})) == [
        "needs_approval:deadline", "deadline_with_required"]
    assert codes(lambda: item_service.update_item(database, HUMAN, ids["task"], {"deadline": "2026-12-22"})) == ["deadline_with_required"]
    assert item_service.update_item(database, HUMAN, ids["task"], {"deadline": "2026-12-22", "deadline_with": "the client"}).item.deadline == "2026-12-22"


def test_a_row_that_waits_on_someone_is_done_only_after_the_wait_is_emptied(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.start_item(database, ALPHA, ids["task"], "session-a")
    item_service.update_item(database, ALPHA, ids["task"], {"waiting_on": "the operator's unlock", "next_check": "2026-12-23", **ACTUALS})
    item_service.move_state(database, ALPHA, ids["task"], State.WAITING)
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["task"], State.DONE, evidence="x https://example.test/proof")) == ["waiting_on_left"]
    assert read_service.get_item(database, ids["task"]).state is State.WAITING
    item_service.update_item(database, ALPHA, ids["task"], {"waiting_on": ""})
    assert item_service.move_state(database, ALPHA, ids["task"], State.DONE, evidence="x https://example.test/proof").item.state is State.DONE


def test_a_task_under_a_project_of_a_goal_with_a_deadline_is_held_to_the_deadline_of_the_goal_above_it(database: DeckDatabase) -> None:
    goal_id = item_service.create_item(database, HUMAN, goal(deadline="2026-12-20", due="2026-12-18")).id
    project_id = item_service.create_item(database, HUMAN, project(parent_id=goal_id, start_planned="2026-12-01", due="2026-12-18")).id
    fields = dict(parent_id=project_id, **ESTIMATES)
    assert codes(lambda: item_service.create_item(database, ALPHA, task(due=None, **fields))) == ["missing_field:due"]
    assert codes(lambda: item_service.create_item(database, ALPHA, task(due="2026-12-21", **fields))) == ["due_after_parent_deadline"]
    made = item_service.create_item(database, ALPHA, task(due="2026-12-20", **fields))
    assert codes(lambda: item_service.update_item(database, ALPHA, made.id, {"due": "2026-12-22"})) == ["due_after_parent_deadline"]
    assert codes(lambda: item_service.update_item(database, ALPHA, made.id, {"due": None})) == ["missing_field:due"]
    assert item_service.update_item(database, ALPHA, made.id, {"due": "2026-12-19"}).item.due == "2026-12-19"
