"""The look at the requests made for the operator: a request whose `done_check` holds is closed by Deck's own writer with the check and what was seen as its proof, one that does not hold (or
could not be looked at) stays open, a check may be written only on a request made for the operator and only as one of the kinds, and a request open past its due day is asked about once for that
day, never one the operator made themselves. The look at the machine is replaced by a function, so no machine is asked."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterator

import pytest

from backend.deck.refused import Refused
from backend.deck.rules.done_check_rules import DoneCheck, Verdict
from backend.deck.sample.ticking_clock import TickingClock
from backend.deck.service import check_service, item_service, read_service
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
from backend.deck.vocabulary import EventKind, NoticeKind, State, WriterKind
from backend.deck.writer import CHECK_WRITER
from backend.tests.deck.builders import HUMAN, build_tree, operator_subtask, tab

ALPHA = tab("alpha", "tab-alpha")
# The days of these tests are the day the sample clock starts: the 20th, the day the parent task is due, so a request due the 14th is late and one due the 20th is not yet.
LATE = "2026-12-14"
TODAY = "2026-12-20"


@pytest.fixture
def database() -> Iterator[DeckDatabase]:
    with DeckDatabase.open(MEMORY_PATH, clock=TickingClock(datetime(2026, 12, 20, 3, 0, tzinfo=timezone.utc))) as opened:
        yield opened


def met(check: DoneCheck) -> Verdict:
    return Verdict(True, "stopped")


def not_met(check: DoneCheck) -> Verdict:
    return Verdict(False, "started")


def request(database: DeckDatabase, ids: dict, writer=ALPHA, **fields) -> int:
    return item_service.create_item(database, writer, operator_subtask(parent_id=ids["task"], **fields)).id or 0


def lines(database: DeckDatabase, item_id: int, kind: EventKind):
    return [event for event in read_service.events_of(database, item_id) if event.kind is kind]


def test_a_request_whose_check_holds_is_closed_by_decks_own_writer_with_the_check_and_what_was_seen_as_the_proof(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = request(database, ids, done_check="vm_stopped Windows11")
    (told,) = check_service.close_met_requests(database, met)
    closed = read_service.get_item(database, row)
    assert closed.state is State.DONE
    assert closed.done_evidence.startswith("機械の確かめ `vm_stopped Windows11` (") and closed.done_evidence.endswith("): stopped")
    change = [event for event in lines(database, row, EventKind.STATE_CHANGED)][-1]
    assert (change.writer_kind, change.writer_id, change.payload["to"]) == (WriterKind.TAB, CHECK_WRITER.id, "done")
    assert (told.kind, told.item_id, told.detail) == (NoticeKind.CHECKED, row, closed.done_evidence)
    assert told.creator.tab == "tab-alpha" and told.creator.tier == "alpha"


def test_the_maker_is_the_tab_that_holds_the_question_and_its_tier_is_the_tier_that_wrote_the_row(database: DeckDatabase) -> None:
    ids = build_tree(database)
    request(database, ids, done_check="port_closed 8443", counterpart_tab="tab-other")
    (told,) = check_service.close_met_requests(database, met)
    assert (told.creator.tab, told.creator.tier) == ("tab-other", "alpha")


def test_a_request_whose_check_does_not_hold_or_could_not_be_looked_at_stays_open_and_is_looked_at_again(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = request(database, ids, done_check="port_closed 8443")
    assert check_service.close_met_requests(database, not_met) == []
    assert read_service.get_item(database, row).state is State.TODO
    assert len(check_service.close_met_requests(database, met)) == 1


def test_only_an_open_request_with_a_check_is_looked_at(database: DeckDatabase) -> None:
    ids = build_tree(database)
    request(database, ids)
    gone = request(database, ids, done_check="port_closed 1")
    item_service.move_state(database, HUMAN, gone, State.CANCELLED, reason="not needed")
    asked: list[DoneCheck] = []

    def look(check: DoneCheck) -> Verdict:
        asked.append(check)
        return Verdict(True, "x")

    assert check_service.close_met_requests(database, look) == [] and asked == []


def test_a_request_that_waits_for_the_human_at_the_pc_is_closed_too_since_the_machine_saw_it_done(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = request(database, ids, done_check="vm_stopped Windows11", needs_human=True)
    assert len(check_service.close_met_requests(database, met)) == 1
    assert read_service.get_item(database, row).state is State.DONE


@pytest.mark.parametrize("line, code", [("nonsense", "invalid_check:unknown_kind"), ("port_closed", "invalid_check:argument_count"), ("vm_stopped -x", "invalid_check:argument_form")])
def test_a_check_that_is_not_one_of_the_kinds_is_refused_when_it_is_written_and_nothing_is_written(database: DeckDatabase, line: str, code: str) -> None:
    ids = build_tree(database)
    row = request(database, ids)
    with pytest.raises(Refused) as caught:
        item_service.update_item(database, ALPHA, row, {"done_check": line})
    assert caught.value.codes == [code]
    assert read_service.get_item(database, row).done_check is None
    with pytest.raises(Refused) as made:
        request(database, ids, done_check=line)
    assert made.value.codes == [code]


def test_a_check_is_written_and_changed_on_a_request_and_refused_on_a_row_that_is_not_one(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = request(database, ids)
    changed = item_service.update_item(database, ALPHA, row, {"done_check": "branch_gone /srv/work/repo feature/y"}).item
    assert changed.done_check == "branch_gone /srv/work/repo feature/y"
    with pytest.raises(Refused) as caught:
        item_service.update_item(database, ALPHA, ids["task"], {"done_check": "port_closed 80"})
    assert caught.value.codes == ["invalid_check:operator_request_only"]


def test_a_request_open_the_day_after_its_due_is_asked_about_once_to_its_maker_and_the_mark_is_in_the_record(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = request(database, ids, due=LATE)
    (told,) = check_service.mark_owed_rechecks(database)
    assert (told.kind, told.item_id, told.detail, told.creator.tab) == (NoticeKind.RECHECK, row, LATE, "tab-alpha")
    (mark,) = lines(database, row, EventKind.NOTED)
    assert mark.payload == {"recheck": LATE} and mark.writer_id == CHECK_WRITER.id
    assert check_service.mark_owed_rechecks(database) == []
    assert check_service.mark_owed_rechecks(database) == []


def test_a_request_is_asked_again_only_when_its_due_day_moved_and_passed_again(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = request(database, ids, due="2026-12-10")
    assert len(check_service.mark_owed_rechecks(database)) == 1
    item_service.update_item(database, ALPHA, row, {"due": "2026-12-12"})
    (again,) = check_service.mark_owed_rechecks(database)
    assert again.detail == "2026-12-12"
    assert check_service.mark_owed_rechecks(database) == []


def test_a_request_not_yet_late_one_the_operator_made_and_one_that_is_closed_are_not_asked_about(database: DeckDatabase) -> None:
    ids = build_tree(database)
    request(database, ids, due=TODAY)
    mine = item_service.create_item(database, HUMAN, operator_subtask(parent_id=ids["task"], due=LATE, counterpart_tab=None)).id or 0
    closed = request(database, ids, due=LATE)
    item_service.move_state(database, HUMAN, closed, State.CANCELLED, reason="not needed")
    assert check_service.mark_owed_rechecks(database) == []
    assert lines(database, mine, EventKind.NOTED) == []


def test_a_request_whose_check_holds_is_closed_before_it_is_asked_about_and_so_never_asked(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = request(database, ids, due=LATE, done_check="port_closed 8443")
    assert len(check_service.close_met_requests(database, met)) == 1
    assert check_service.mark_owed_rechecks(database) == [] and lines(database, row, EventKind.NOTED) == []
