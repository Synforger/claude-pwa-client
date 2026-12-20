"""What a row says of how it stands now and how sure its due day is: a tab that puts a row into a wait gives the day it is looked at next (the operator's write is not asked), the holder is told when that day has passed
and when what a due day follows has moved (each once), a due day is sure only when it follows something (the operator's words give `operator` themselves), the work done on a row is lines of its record whether it has
a folder or not (newest first), and the time a state was written is read from the record. The calendar is not asked: the days follow rows."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterator

import pytest

from backend.deck.refused import Refused
from backend.deck.rules.due_follows import ESTIMATE, SURE, due_kind_of, with_operator_follow
from backend.deck.rules.wait_rules import standing_wait_problems
from backend.deck.sample.ticking_clock import TickingClock
from backend.deck.service import follow_check_service, item_service, read_service
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
from backend.deck.vocabulary import EventKind, Mark, NoticeKind, State
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, build_tree, operator_subtask, tab, task

ALPHA = tab("alpha", "tab-alpha")
# The days of these tests are the day the sample clock starts: the 20th.
PASSED = "2026-12-19"
COMING = "2026-12-23"


@pytest.fixture
def database() -> Iterator[DeckDatabase]:
    with DeckDatabase.open(MEMORY_PATH, clock=TickingClock(datetime(2026, 12, 20, 3, 0, tzinfo=timezone.utc))) as opened:
        yield opened


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def another_task(database: DeckDatabase, ids: dict, **more) -> int:
    return item_service.create_item(database, ALPHA, task(parent_id=ids["project"], **ESTIMATES, **ACTUALS, **more)).id or 0


def waiting_task(database: DeckDatabase, ids: dict, next_check: str) -> int:
    row = another_task(database, ids)
    item_service.update_item(database, ALPHA, row, {"next_check": next_check})
    item_service.move_state(database, ALPHA, row, State.WAITING)
    return row


def test_a_tab_that_puts_a_row_into_a_wait_is_asked_the_day_it_is_looked_at_next(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.move_state(database, ALPHA, ids["task"], State.WAITING)) == ["missing_field:next_check"]
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], {"waiting_on": "beta"})) == ["missing_field:next_check"]
    item_service.update_item(database, ALPHA, ids["task"], {"next_check": COMING})
    assert item_service.move_state(database, ALPHA, ids["task"], State.WAITING).item.next_check == COMING


def test_the_operators_write_and_a_request_for_the_operator_are_not_asked_for_the_day(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert item_service.move_state(database, HUMAN, ids["task"], State.WAITING).item.state is State.WAITING
    to_do = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"], recommendation=None, candidates=())).id or 0
    assert item_service.move_state(database, ALPHA, to_do, State.WAITING).item.state is State.WAITING


def test_a_row_that_leaves_its_wait_holds_no_day_to_look_at(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = waiting_task(database, ids, COMING)
    assert item_service.move_state(database, ALPHA, row, State.TODO).item.next_check is None


def test_a_waiting_row_without_a_day_stands_under_the_rules_as_a_row_made_before_them() -> None:
    assert standing_wait_problems(task(state=State.WAITING)) == ["missing_field:next_check"]
    assert standing_wait_problems(task(state=State.WAITING, next_check=COMING)) == []
    assert standing_wait_problems(task(state=State.TODO)) == []
    assert standing_wait_problems(operator_subtask(state=State.WAITING, recommendation=None, candidates=())) == []


def test_the_holder_is_told_once_for_each_next_check_day_that_has_passed(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = waiting_task(database, ids, PASSED)
    waiting_task(database, ids, COMING)
    (told,) = follow_check_service.mark_passed_next_checks(database)
    assert (told.kind, told.item_id, told.detail, told.creator.tier) == (NoticeKind.NEXT_CHECK, row, PASSED, "alpha")
    assert follow_check_service.mark_passed_next_checks(database) == []
    item_service.update_item(database, ALPHA, row, {"next_check": "2026-12-20"})
    assert [notice.detail for notice in follow_check_service.mark_passed_next_checks(database)] == []


def test_a_row_past_its_next_check_day_carries_the_mark_and_a_row_not_yet_does_not(database: DeckDatabase) -> None:
    ids = build_tree(database)
    late, early = waiting_task(database, ids, PASSED), waiting_task(database, ids, COMING)
    marks = read_service.marks_of_all(database)
    assert Mark.NEXT_CHECK_PASSED in marks[late] and Mark.NEXT_CHECK_PASSED not in marks.get(early, [])


def test_a_due_day_is_sure_only_when_it_follows_something() -> None:
    assert due_kind_of(task(due="2026-12-20")) == ESTIMATE
    assert due_kind_of(task(due="2026-12-20", due_follows="deadline:1")) == SURE
    assert due_kind_of(task(due=None)) is None


def test_the_operators_words_give_a_due_day_that_follows_the_operator_and_a_tab_that_names_its_own_follow_keeps_it() -> None:
    assert with_operator_follow({"due": "2026-12-22"}, said_by_operator=True) == {"due": "2026-12-22", "due_follows": "operator"}
    assert with_operator_follow({"due": "2026-12-22"}, said_by_operator=False) == {"due": "2026-12-22"}
    assert with_operator_follow({"title": "x"}, said_by_operator=True) == {"title": "x"}
    assert with_operator_follow({"due": "2026-12-22", "due_follows": "after:3"}, said_by_operator=True)["due_follows"] == "after:3"


def test_a_follow_that_names_a_row_that_is_not_there_or_is_no_form_is_refused(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], {"due_follows": "after:999"})) == ["invalid_due_follows:row_not_found"]
    assert codes(lambda: item_service.update_item(database, ALPHA, ids["task"], {"due_follows": "someday"})) == ["invalid_due_follows:unreadable"]
    assert item_service.update_item(database, ALPHA, ids["task"], {"due_follows": f"deadline:{ids['goal']}"}).item.due_follows == f"deadline:{ids['goal']}"


def test_the_holder_is_told_when_what_a_due_day_follows_moves_and_only_then(database: DeckDatabase) -> None:
    ids = build_tree(database)
    follower = another_task(database, ids, due_follows=f"after:{ids['task']}")
    assert follow_check_service.mark_moved_follows(database) == []
    assert follow_check_service.mark_moved_follows(database) == []
    item_service.update_item(database, ALPHA, ids["task"], {"due": "2026-12-19"})
    (told,) = follow_check_service.mark_moved_follows(database)
    assert (told.kind, told.item_id, told.creator.tier) == (NoticeKind.DUE_FOLLOW, follower, "alpha")
    assert told.detail == f"行 {ids['task']} の期日が 2026-12-20 から 2026-12-19 に動きました"
    assert follow_check_service.mark_moved_follows(database) == []


def test_the_work_done_on_a_row_is_lines_of_its_record_newest_first_and_needs_no_folder(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.add_log_line(database, ALPHA, ids["task"], what="  ")) == ["missing_field:what"]
    item_service.add_log_line(database, ALPHA, ids["task"], what="read the code")
    item_service.add_log_line(database, ALPHA, ids["task"], what="wrote the test", decided="keep it small", next_step="run it")
    notes = read_service.notes_of(database, ids["task"])
    assert [event.kind for event in notes] == [EventKind.LOGGED] * 2
    assert [event.payload for event in notes] == [{"what": "wrote the test", "decided": "keep it small", "next": "run it"}, {"what": "read the code"}]
    assert read_service.get_item(database, ids["task"]).work_path is None


def test_the_time_a_state_was_written_is_the_time_of_the_last_line_that_moved_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.start_item(database, ALPHA, ids["task"], "s1")
    moved = [event for event in read_service.events_of(database, ids["task"]) if event.kind is EventKind.STATE_CHANGED][-1]
    assert read_service.state_times_of_all(database)[ids["task"]] == moved.at
    item_service.add_log_line(database, ALPHA, ids["task"], what="a note does not move the state")
    assert read_service.state_times_of_all(database)[ids["task"]] == moved.at
