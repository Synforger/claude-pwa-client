"""Moving a state, taking a row up with the session that does, answering, writing actuals, and who is told after a write."""
from __future__ import annotations

import pytest

from backend.deck.refused import Refused
from backend.deck.service import item_service, label_service, link_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, EventKind, LinkKind, NoticeKind, State
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, build_tree, emptied, subtask, tab, task

ALPHA = tab("alpha", "tab-alpha")
ALPHA_SAID = ALPHA.with_operator_said("drop it")
BETA = tab("beta", "tab-beta")


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def lines(database: DeckDatabase, item_id: int, kind: EventKind):
    return [event for event in read_service.events_of(database, item_id) if event.kind is kind]


def another_task(database: DeckDatabase, ids: dict, tier: str = "alpha", **more) -> int:
    return item_service.create_item(database, tab(tier), task(
        parent_id=ids["project"], assignee=tier, **ESTIMATES, **ACTUALS, **more)).id


def finish(database: DeckDatabase, writer, item_id: int, **more):
    """Write the actuals a task is done with, then move it to done."""
    item_service.record_actual(database, writer, item_id, head_pct=1.5, children_pct=2.5, hours=3.5)
    return item_service.move_state(database, writer, item_id, State.DONE, **more)


def question(database: DeckDatabase, ids: dict, **more) -> int:
    fields = dict(parent_id=ids["task"], assignee=OPERATOR, due="2026-12-14", recommendation="a", candidates=("a", "b"),
                  counterpart_tab="tab-alpha", done_condition="decided", **more)
    return item_service.create_item(database, ALPHA, subtask(**fields)).id


def test_a_move_changes_the_state_and_adds_a_line_with_the_old_and_the_new(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.update_item(database, ALPHA, ids["task"], {"next_check": "2026-12-23"})
    result = item_service.move_state(database, ALPHA, ids["task"], State.WAITING)
    assert result.item.state is State.WAITING and read_service.get_item(database, ids["task"]).state is State.WAITING
    assert lines(database, ids["task"], EventKind.STATE_CHANGED)[0].payload == {"from": "todo", "to": "waiting"}


def test_a_state_given_as_text_is_read_and_a_wrong_word_is_refused(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert item_service.move_state(database, ALPHA, ids["task"], "doing").item.state is State.DOING
    with pytest.raises(ValueError):
        item_service.move_state(database, ALPHA, ids["task"], "finished")


def test_a_task_is_done_with_its_proof_and_the_proof_is_a_line_of_its_own(database: DeckDatabase) -> None:
    ids = build_tree(database)
    done = finish(database, ALPHA, ids["task"], evidence="commit 9 https://example.test/proof")
    assert (done.item.state, done.item.done_evidence) == (State.DONE, "commit 9 https://example.test/proof")
    assert lines(database, ids["task"], EventKind.EVIDENCE_CHANGED)[0].payload == {"done_evidence": {"from": None, "to": "commit 9 https://example.test/proof"}}


def test_a_task_is_not_done_without_proof_by_a_stranger_or_twice_and_nothing_is_written(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.record_actual(database, ALPHA, ids["task"], head_pct=1.5, children_pct=2.5, hours=3.5)
    count = len(read_service.events_of(database))
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["task"], State.DONE)) == ["evidence_required"]
    assert codes(lambda: item_service.move_state(database, BETA, ids["task"], State.DONE, evidence="x https://example.test/proof")) == ["not_the_closer:task"]
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["task"], State.TODO)) == ["already_in_state"]
    assert len(read_service.events_of(database)) == count
    assert read_service.get_item(database, ids["task"]).state is State.TODO


def test_the_owner_closes_a_project_and_a_stranger_does_not(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.move_state(database, HUMAN, ids["task"], State.CANCELLED, reason="settled before the project is done")
    assert codes(lambda: item_service.move_state(database, BETA, ids["project"], State.DONE)) == ["not_the_closer:project"]
    assert item_service.move_state(database, ALPHA, ids["project"], State.DONE).item.state is State.DONE


def test_a_cancel_keeps_its_reason_and_leaving_the_cancel_clears_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.move_state(database, ALPHA_SAID, ids["task"], State.CANCELLED)) == ["cancel_reason_required"]
    cancelled = item_service.move_state(database, ALPHA_SAID, ids["task"], State.CANCELLED, reason="dropped")
    assert cancelled.item.cancel_reason == "dropped"
    assert lines(database, ids["task"], EventKind.STATE_CHANGED)[-1].payload == {"from": "todo", "to": "cancelled", "reason": "dropped"}
    assert item_service.move_state(database, ALPHA, ids["task"], State.TODO).item.cancel_reason is None


def test_a_provisional_row_is_confirmed_only_by_the_human_and_a_tab_may_cancel_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    provisional = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], state=State.PROVISIONAL)).id
    emptied(database, provisional, "assignee", "done_condition")
    assert codes(lambda: item_service.move_state(database, ALPHA, provisional, State.TODO)) == ["operator_only:confirm_provisional"]
    assert codes(lambda: item_service.move_state(database, HUMAN, provisional, State.TODO)) == [
        "missing_field:assignee", "missing_field:done_condition"]
    item_service.update_item(database, ALPHA, provisional, {"assignee": "alpha", "done_condition": "x"})
    assert item_service.move_state(database, HUMAN, provisional, State.TODO).item.state is State.TODO


def test_a_provisional_row_under_a_theme_is_confirmed_only_with_the_due_day_a_made_row_holds(database: DeckDatabase) -> None:
    ids = build_tree(database)
    provisional = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], state=State.PROVISIONAL)).id
    emptied(database, provisional, "due", "start_planned")
    problems = codes(lambda: item_service.move_state(database, HUMAN, provisional, State.TODO))
    assert "missing_field:due" in problems
    assert read_service.get_item(database, provisional).state is State.PROVISIONAL
    item_service.update_item(database, ALPHA, provisional, {"start_planned": "2026-12-02", "due": "2026-12-10"})
    assert item_service.move_state(database, HUMAN, provisional, State.TODO).item.state is State.TODO


def test_a_tab_cancels_its_own_provisional_row_with_a_reason(database: DeckDatabase) -> None:
    ids = build_tree(database)
    provisional = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], state=State.PROVISIONAL)).id
    emptied(database, provisional, "assignee", "done_condition")
    assert item_service.move_state(database, ALPHA, provisional, State.CANCELLED, reason="mistake").item.state is State.CANCELLED


def test_taking_a_row_up_writes_the_session_and_the_day_it_began(database: DeckDatabase) -> None:
    ids = build_tree(database)
    result = item_service.start_item(database, ALPHA, ids["task"], "session-1")
    assert result.item.state is State.DOING and result.item.start_actual == "2026-12-01"
    assert [e.payload for e in lines(database, ids["task"], EventKind.STARTED)] == [{"session_id": "session-1"}]
    assert lines(database, ids["task"], EventKind.DATES_CHANGED)[0].payload == {"start_actual": {"from": None, "to": "2026-12-01"}}


def test_a_session_that_takes_over_a_row_already_taken_up_leaves_a_line_and_moves_nothing(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.start_item(database, ALPHA, ids["task"], "session-1")
    changes = len(lines(database, ids["task"], EventKind.STATE_CHANGED))
    item_service.start_item(database, ALPHA, ids["task"], "session-2")
    assert [e.payload["session_id"] for e in lines(database, ids["task"], EventKind.STARTED)] == ["session-1", "session-2"]
    assert len(lines(database, ids["task"], EventKind.STATE_CHANGED)) == changes


def test_a_row_taken_up_again_after_a_wait_keeps_the_first_day_it_began(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.start_item(database, ALPHA, ids["task"], "s1")
    item_service.update_item(database, ALPHA, ids["task"], {"next_check": "2026-12-23"})
    item_service.move_state(database, ALPHA, ids["task"], State.WAITING)
    assert item_service.start_item(database, ALPHA, ids["task"], "s2").item.start_actual == "2026-12-01"


def test_a_session_is_needed_to_take_a_row_up_and_goes_with_no_other_move(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.start_item(database, ALPHA, ids["task"], "  ")) == ["session_id_required"]
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["task"], State.WAITING, session_id="s")) == [
        "session_id_only_when_starting"]


def test_actuals_are_written_as_given_and_each_change_is_a_line(database: DeckDatabase) -> None:
    ids = build_tree(database)
    result = item_service.record_actual(database, ALPHA, ids["task"], head_pct=1.5, hours=2.0)
    assert (result.item.actual_head_pct, result.item.actual_children_pct, result.item.actual_hours) == (1.5, None, 2.0)
    assert sorted(next(iter(e.payload)) for e in lines(database, ids["task"], EventKind.ACTUAL_CHANGED)) == [
        "actual_head_pct", "actual_hours"]
    item_service.record_actual(database, ALPHA, ids["task"], hours=3.0)
    assert read_service.get_item(database, ids["task"]).actual_head_pct == 1.5


def test_actuals_need_a_number_and_a_goal_holds_none(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.record_actual(database, ALPHA, ids["task"])) == ["nothing_to_record"]
    assert codes(lambda: item_service.record_actual(database, ALPHA, ids["task"], hours=-1.0)) == ["negative_amount:actual_hours"]
    assert codes(lambda: item_service.record_actual(database, HUMAN, ids["goal"], hours=1.0)) == ["goal_has_no_estimate"]


def test_when_the_last_thing_a_row_waited_for_is_done_the_tab_that_holds_it_is_told(database: DeckDatabase) -> None:
    ids = build_tree(database)
    waiting = another_task(database, ids, "beta")
    link_service.add_link(database, BETA, waiting, LinkKind.DEPENDS, ids["task"])
    result = finish(database, ALPHA, ids["task"], evidence="x https://example.test/proof")
    assert [(n.kind, n.to, n.item_id, n.detail) for n in result.notices] == [(NoticeKind.UNBLOCKED, "beta", waiting, "task")]
    assert lines(database, waiting, EventKind.DEPENDENCY_RESOLVED)[0].payload == {"prerequisite_id": ids["task"], "prerequisite_title": "task"}


def test_no_notice_while_the_row_still_waits_for_another_thing_but_the_resolve_is_recorded(database: DeckDatabase) -> None:
    ids = build_tree(database)
    other = another_task(database, ids)
    waiting = another_task(database, ids, "beta")
    link_service.add_link(database, BETA, waiting, LinkKind.DEPENDS, ids["task"])
    link_service.add_link(database, BETA, waiting, LinkKind.DEPENDS, other)
    result = finish(database, ALPHA, ids["task"], evidence="x https://example.test/proof")
    assert result.notices == () and len(lines(database, waiting, EventKind.DEPENDENCY_RESOLVED)) == 1
    assert [n.item_id for n in finish(database, ALPHA, other, evidence="y https://example.test/proof").notices] == [waiting]


def test_a_wait_on_another_file_keeps_the_row_waiting_and_no_notice_goes(database: DeckDatabase) -> None:
    ids = build_tree(database)
    waiting = another_task(database, ids, "beta")
    link_service.add_link(database, BETA, waiting, LinkKind.DEPENDS, ids["task"])
    link_service.add_link(database, BETA, waiting, LinkKind.DEPENDS, external_db="shared")
    assert finish(database, ALPHA, ids["task"], evidence="x https://example.test/proof").notices == ()


def test_a_row_held_by_the_operator_or_closed_is_not_told(database: DeckDatabase) -> None:
    ids = build_tree(database)
    held = question(database, {**ids, "task": another_task(database, ids, "beta")})
    link_service.add_link(database, ALPHA, held, LinkKind.DEPENDS, ids["task"])
    assert finish(database, ALPHA, ids["task"], evidence="x https://example.test/proof").notices == ()


def test_a_cancelled_thing_does_not_free_the_rows_that_waited_for_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    waiting = another_task(database, ids, "beta")
    link_service.add_link(database, BETA, waiting, LinkKind.DEPENDS, ids["task"])
    assert item_service.move_state(database, ALPHA_SAID, ids["task"], State.CANCELLED, reason="r").notices == ()
    assert lines(database, waiting, EventKind.DEPENDENCY_RESOLVED) == []


def test_the_operator_answers_a_row_in_one_write_and_the_tab_that_holds_it_is_told(database: DeckDatabase) -> None:
    ids = build_tree(database)
    held = question(database, ids, needs_human=True)
    result = item_service.answer_item(database, HUMAN, held, "b")
    assert (result.item.state, result.item.answer) == (State.DONE, "b")
    assert [(n.kind, n.to) for n in result.notices] == [(NoticeKind.ANSWERED, "tab-alpha")]
    assert [e.writer_kind.value for e in lines(database, held, EventKind.ANSWERED)] == ["human"]


def test_a_tab_cannot_close_a_row_that_needs_a_human_answer_by_writing_the_answer(database: DeckDatabase) -> None:
    ids = build_tree(database)
    held = question(database, ids, needs_human=True)
    assert codes(lambda: item_service.answer_item(database, ALPHA, held, "a")) == ["human_answer_required"]
    assert read_service.get_item(database, held).state is State.TODO and read_service.get_item(database, held).answer is None


def test_the_tab_that_holds_a_question_records_what_the_operator_said_in_its_conversation(database: DeckDatabase) -> None:
    ids = build_tree(database)
    held = question(database, ids)
    result = item_service.answer_item(database, ALPHA, held, "a")
    assert (result.item.state, result.item.answer) == (State.DONE, "a")
    assert [e.writer_kind.value for e in lines(database, held, EventKind.STATE_CHANGED)] == ["tab"]


def test_a_tab_that_quotes_the_operator_answers_a_row_that_needs_a_human_and_the_row_keeps_them(database: DeckDatabase) -> None:
    ids = build_tree(database)
    held = question(database, ids, needs_human=True, done_evidence="decided in the call")
    last = ALPHA.with_operator_said("tidy the notes")
    assert codes(lambda: item_service.answer_item(database, last, held, "cheaper")) == ["human_answer_required"]
    assert read_service.get_item(database, held).done_evidence == "decided in the call"
    result = item_service.answer_item(database, ALPHA.with_operator_said("take the cheaper one", quoted=True), held, "cheaper")
    assert (result.item.state, result.item.answer) == (State.DONE, "cheaper")
    assert result.item.done_evidence == "decided in the call\noperator said: take the cheaper one"
    assert [e.writer_kind.value for e in lines(database, held, EventKind.ANSWERED)] == ["tab"]
    assert result.item.needs_human is True


def test_the_operators_words_open_the_answer_of_the_tab_that_holds_the_row_and_no_other_door(database: DeckDatabase) -> None:
    ids = build_tree(database)
    held = question(database, ids, needs_human=True)
    stranger = tab("beta", "tab-beta").with_operator_said("yes", quoted=True)
    assert codes(lambda: item_service.answer_item(database, stranger, held, "a")) == ["not_the_closer:subtask"]
    assert codes(lambda: item_service.update_item(database, ALPHA.with_operator_said("yes", quoted=True), held, {"needs_human": False})) == ["human_only:needs_human"]
    assert read_service.get_item(database, held).state is State.TODO and read_service.get_item(database, held).done_evidence is None


def test_the_words_of_the_operator_are_not_kept_for_a_row_a_tab_may_answer_by_itself_unless_it_carries_them(database: DeckDatabase) -> None:
    ids = build_tree(database)
    plain = question(database, ids)
    assert item_service.answer_item(database, ALPHA, plain, "a").item.done_evidence is None
    carried = question(database, ids)
    assert item_service.answer_item(database, ALPHA.with_operator_said("a, please"), carried, "a").item.done_evidence == "operator said: a, please"


def test_a_stranger_tab_cannot_answer_a_row_it_does_not_hold(database: DeckDatabase) -> None:
    ids = build_tree(database)
    held = question(database, ids)
    assert codes(lambda: item_service.answer_item(database, BETA, held, "a")) == ["not_the_closer:subtask"]
    assert read_service.get_item(database, held).answer is None


def test_a_row_answered_already_keeps_its_state_when_the_answer_is_written_again(database: DeckDatabase) -> None:
    ids = build_tree(database)
    held = question(database, ids)
    item_service.answer_item(database, HUMAN, held, "a")
    again = item_service.answer_item(database, HUMAN, held, "b")
    assert (again.item.state, again.item.answer) == (State.DONE, "b")


def test_every_write_that_adds_a_line_takes_a_time_for_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    other = another_task(database, ids, "beta")
    held = question(database, ids)
    when = iter(f"2026-10-{day:02d}T00:00:00+00:00" for day in range(1, 20))
    item_service.start_item(database, ALPHA, ids["task"], "s1", at=next(when))
    item_service.record_actual(database, ALPHA, ids["task"], head_pct=1.0, children_pct=1.0, hours=1.0, at=next(when))
    item_service.answer_item(database, HUMAN, held, "a", at=next(when))
    item_service.move_state(database, ALPHA, ids["task"], State.DONE, evidence="x https://example.test/proof", at=next(when))
    link_service.add_link(database, BETA, other, LinkKind.DEPENDS, external_db="shared", at=next(when))
    label_service.add_to_list(database, BETA, "x", "a label", at=next(when))
    label_service.add_label(database, BETA, other, "x", at=next(when))
    label_service.remove_label(database, BETA, other, "x", at=next(when))
    times = [event.at for event in read_service.events_of(database) if event.at.startswith("2026-10-")]
    assert len(times) >= 9 and times == sorted(times)
    assert {event.at[:7] for event in read_service.events_of(database, ids["task"])[3:]} == {"2026-10"}


def test_a_row_is_not_taken_up_without_its_estimates_nor_done_without_its_actuals_and_nothing_is_written(database: DeckDatabase) -> None:
    ids = build_tree(database)
    bare = another_task(database, ids)
    item_service.update_item(database, ALPHA, bare, {"estimate_hours": None, "actual_hours": None})
    count = len(read_service.events_of(database))
    assert codes(lambda: item_service.start_item(database, ALPHA, bare, "s1")) == ["missing_field:estimate_hours"]
    assert codes(lambda: item_service.move_state(database, ALPHA, bare, State.DOING)) == ["missing_field:estimate_hours"]
    assert read_service.get_item(database, bare).state is State.TODO and len(read_service.events_of(database)) == count
    item_service.update_item(database, ALPHA, bare, {"estimate_hours": 2.0})
    item_service.start_item(database, ALPHA, bare, "s1")
    count = len(read_service.events_of(database))
    assert codes(lambda: item_service.move_state(database, ALPHA, bare, State.DONE, evidence="x https://example.test/proof")) == ["missing_field:actual_hours"]
    assert read_service.get_item(database, bare).state is State.DOING and len(read_service.events_of(database)) == count
    item_service.record_actual(database, ALPHA, bare, hours=2.0)
    assert item_service.move_state(database, ALPHA, bare, State.DONE, evidence="x https://example.test/proof").item.state is State.DONE


def test_a_row_in_doing_without_estimates_may_have_its_other_fields_mended_but_is_not_made_so(database: DeckDatabase) -> None:
    ids = build_tree(database)
    bare_doing = another_task(database, ids)
    item_service.start_item(database, ALPHA, bare_doing, "s1")
    item_service.update_item(database, ALPHA, bare_doing, {"estimate_head_pct": None, "estimate_children_pct": None, "estimate_hours": None})
    assert item_service.update_item(database, ALPHA, bare_doing, {"description": "mended"}).item.description == "mended"
    assert item_service.start_item(database, ALPHA, bare_doing, "s2").item.state is State.DOING
    assert codes(lambda: item_service.create_item(database, ALPHA, task(
        parent_id=ids["project"], state=State.DOING))) == [f"missing_field:{name}" for name in ESTIMATES]
    made = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], state=State.DOING, **ESTIMATES))
    assert made.state is State.DOING


def test_a_row_of_an_outside_list_moved_to_doing_or_done_is_asked_for_the_values_of_the_move(database: DeckDatabase) -> None:
    ids = build_tree(database)
    fields = {"level": "task", "parent_id": ids["project"], "title": "listed", "assignee": "alpha", "done_condition": "x",
              "start_planned": "2026-12-08", "due": "2026-12-15"}
    item_service.upsert_by_source(database, ALPHA, "list", "1", {**fields, "state": "todo"})
    assert codes(lambda: item_service.upsert_by_source(database, ALPHA, "list", "1", {**fields, "state": "doing"})) == [
        f"missing_field:{name}" for name in ESTIMATES]
    assert item_service.upsert_by_source(database, ALPHA, "list", "1", {**fields, "state": "doing", **ESTIMATES}).item.state is State.DOING


def task_that_needs(database: DeckDatabase, ids: dict, other_id: int) -> int:
    waiting = another_task(database, ids)
    link_service.add_link(database, ALPHA, waiting, LinkKind.DEPENDS, other_id)
    return waiting


def test_a_row_is_taken_up_and_done_only_after_what_it_depends_on_is_done(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first = ids["task"]
    second = task_that_needs(database, ids, first)
    assert codes(lambda: item_service.start_item(database, ALPHA, second, "session-a")) == [f"dependency_open:{first}"]
    assert codes(lambda: item_service.move_state(database, ALPHA, second, State.DOING)) == [f"dependency_open:{first}"]
    assert read_service.get_item(database, second).state is State.TODO
    item_service.start_item(database, ALPHA, first, "session-a")
    finish(database, ALPHA, first, evidence="x https://example.test/proof")
    assert item_service.start_item(database, ALPHA, second, "session-b").item.state is State.DOING
    assert finish(database, ALPHA, second, evidence="x https://example.test/proof").item.state is State.DONE


def test_a_row_that_was_taken_up_before_its_dependency_was_added_is_stopped_only_when_it_moves_to_done(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second = another_task(database, ids)
    item_service.start_item(database, ALPHA, second, "session-a")
    link_service.add_link(database, ALPHA, second, LinkKind.DEPENDS, ids["task"])
    item_service.update_item(database, ALPHA, second, {"next_step": "still doing"})
    item_service.record_actual(database, ALPHA, second, head_pct=1.0, children_pct=1.0, hours=1.0)
    assert codes(lambda: item_service.move_state(database, ALPHA, second, State.DONE, evidence="x https://example.test/proof")) == [f"dependency_open:{ids['task']}"]


def test_a_dependency_that_was_cancelled_lets_the_row_through(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second = task_that_needs(database, ids, ids["task"])
    item_service.move_state(database, ALPHA_SAID, ids["task"], State.CANCELLED, reason="not needed")
    assert item_service.start_item(database, ALPHA, second, "session-a").item.state is State.DOING


def test_a_dependency_on_another_file_does_not_stop_a_row(database: DeckDatabase) -> None:
    ids = build_tree(database)
    link_service.add_link(database, ALPHA, ids["task"], LinkKind.DEPENDS, external_db="company")
    assert item_service.start_item(database, ALPHA, ids["task"], "session-a").item.state is State.DOING


def test_a_row_whose_dependency_is_open_may_still_be_put_to_wait(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second = task_that_needs(database, ids, ids["task"])
    item_service.update_item(database, ALPHA, second, {"next_check": "2026-12-23"})
    assert item_service.move_state(database, ALPHA, second, State.WAITING).item.state is State.WAITING


def test_the_operator_is_stopped_by_the_same_dependency(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second = task_that_needs(database, ids, ids["task"])
    assert codes(lambda: item_service.move_state(database, HUMAN, second, State.DOING)) == [f"dependency_open:{ids['task']}"]


def test_a_move_to_someday_drops_the_due_day_and_the_record_keeps_the_value_that_went(database: DeckDatabase) -> None:
    ids = build_tree(database)
    moved = item_service.move_state(database, ALPHA, ids["task"], State.SOMEDAY)
    assert moved.item.state is State.SOMEDAY and moved.item.due is None
    changed = lines(database, ids["task"], EventKind.DATES_CHANGED)
    assert changed[-1].payload == {"due": {"from": "2026-12-20", "to": None}}


def test_a_row_that_holds_a_deadline_cannot_be_put_away_for_someday(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.update_item(database, HUMAN, ids["task"], {"deadline": "2026-12-25", "deadline_with": "the client"})
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["task"], State.SOMEDAY)) == ["someday_has_no_dates"]
    assert read_service.get_item(database, ids["task"]).state is State.TODO


def test_a_row_brought_back_from_someday_under_a_dated_row_needs_a_due_day_that_fits(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.move_state(database, ALPHA, ids["task"], State.SOMEDAY)
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["task"], State.TODO)) == ["missing_field:due"]
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["task"], State.TODO, due="2027-01-05")) == [
        "due_after_parent_deadline"]
    assert read_service.get_item(database, ids["task"]).state is State.SOMEDAY
    back = item_service.move_state(database, ALPHA, ids["task"], State.TODO, due="2026-12-22")
    assert back.item.state is State.TODO and back.item.due == "2026-12-22"
    assert lines(database, ids["task"], EventKind.DATES_CHANGED)[-1].payload == {"due": {"from": None, "to": "2026-12-22"}}
