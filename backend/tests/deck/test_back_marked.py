"""A row put back to provisional carries only a mark that its shape waits for the operator: its holder starts it, makes it wait, closes it, cancels it and
mends its fields as the row it was, `mine` holds it (marked), the operator's confirmation takes the mark off and asks no field again, and a row made
provisional (a proposal) is still not taken up."""
from __future__ import annotations

import pytest

from backend.deck.proposal import ProposalWords
from backend.deck.refused import Refused
from backend.deck.service import item_service, proposal_service, read_service
from backend.deck.service.item_insert import insert_with_record
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import State
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, build_tree, operator_subtask, tab, task

ALPHA = tab("alpha", "tab-alpha")
BETA = tab("beta", "tab-beta")
SAID = ALPHA.with_operator_said("put them all back to provisional")
WORDS = ProposalWords("the operator wants to look at each", "puts rows back to provisional", "the operator: put them back", "last", "now", "then")


def row(database: DeckDatabase, number: int):
    found = read_service.get_item(database, number)
    assert found is not None
    return found


def marked_task(database: DeckDatabase, ids: dict, state: State = State.TODO, **fields) -> int:
    number = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title=f"was {state.value}", **ESTIMATES, **ACTUALS, **fields)).id or 0
    if state is not State.TODO:
        item_service.move_state(database, ALPHA, number, state)
    proposal_service.put_back(database, SAID, [number], proposal="back", words=WORDS, book="personal")
    assert row(database, number).state is State.PROVISIONAL
    return number


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def test_the_holder_starts_a_row_that_went_back_and_the_mark_stays_until_the_operator_decides(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = marked_task(database, ids)
    assert item_service.start_item(database, ALPHA, number, "session-1").item.state is State.DOING
    (bundle, entries), = proposal_service.live_proposals(database)
    assert [item.id for _, item in entries] == [number] and [item.id for item, _ in read_service.list_back_marked_mine(database, "alpha")] == [number]
    proposal_service.decide(database, HUMAN, bundle.id)
    assert row(database, number).state is State.DOING and proposal_service.live_proposals(database) == []


def test_the_holder_makes_it_wait_closes_it_and_cancels_it_as_the_row_it_was(database: DeckDatabase) -> None:
    ids = build_tree(database)
    waiting, done, cancelled = (marked_task(database, ids) for _ in range(3))
    item_service.update_item(database, ALPHA, waiting, {"next_check": "2026-12-23"})
    assert item_service.move_state(database, ALPHA, waiting, State.WAITING).item.state is State.WAITING
    assert item_service.move_state(database, ALPHA, done, State.DONE, evidence="commit abc https://example.test/proof").item.state is State.DONE
    assert item_service.move_state(database, ALPHA, cancelled, State.CANCELLED, reason="not needed").item.state is State.CANCELLED
    assert [item.id for _, entries in proposal_service.live_proposals(database) for _, item in entries] == [waiting]


def test_the_holder_mends_its_fields_and_a_move_to_the_state_it_went_back_from_only_takes_the_provisional_state_off(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = marked_task(database, ids)
    assert item_service.update_item(database, ALPHA, number, {"title": "mended"}).item.title == "mended"
    restored = item_service.move_state(database, ALPHA, number, State.TODO).item
    assert restored.state is State.TODO and restored.title == "mended" and len(proposal_service.live_proposals(database)) == 1


def test_a_row_that_went_back_is_judged_as_the_row_it_was(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = marked_task(database, ids)
    assert codes(lambda: item_service.move_state(database, BETA, number, State.DONE, evidence="x https://example.test/proof")) == ["not_the_closer:task"]
    assert codes(lambda: item_service.move_state(database, ALPHA, number, State.DONE)) == ["evidence_required"]
    assert row(database, number).state is State.PROVISIONAL


def test_a_row_made_provisional_is_still_not_taken_up_by_its_holder(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = item_service.make_item(database, ALPHA, task(parent_id=ids["project"], title="a proposal", state=State.PROVISIONAL), proposal="map", words=WORDS).item.id or 0
    assert codes(lambda: item_service.start_item(database, ALPHA, made, "session-1")) == ["operator_only:confirm_provisional"]
    assert read_service.count_provisional_mine(database, "alpha") >= 1 and made not in [item.id for item, _ in read_service.list_mine(database, "alpha")]


def test_confirming_a_row_that_went_back_asks_no_field_that_it_did_not_need_before(database: DeckDatabase) -> None:
    """A request of the operator's with no recommendation, put back, is confirmed back to the state it was in."""
    ids = build_tree(database)
    with database.transaction() as connection:
        request = insert_with_record(connection, database.stamp(), HUMAN, operator_subtask(parent_id=ids["task"], title="asks the operator", recommendation=None, candidates=())).id or 0
    proposal_service.put_back(database, SAID, [request], proposal="back", words=WORDS, book="personal")
    (bundle, _), = proposal_service.live_proposals(database)
    decided = proposal_service.decide(database, HUMAN, bundle.id)
    assert decided.settled == 1 and decided.left == 0
    assert row(database, request).state is State.TODO and row(database, request).recommendation is None


def test_only_the_operator_confirms_and_a_tab_with_no_words_is_refused_without_a_write(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = marked_task(database, ids)
    (bundle, _), = proposal_service.live_proposals(database)
    assert codes(lambda: proposal_service.decide(database, ALPHA, bundle.id)) == ["operator_only:confirm_provisional"]
    assert row(database, number).state is State.PROVISIONAL and len(proposal_service.live_proposals(database)) == 1


def test_withdrawing_the_bundle_puts_back_a_row_that_is_still_provisional_and_leaves_one_that_went_on(database: DeckDatabase) -> None:
    ids = build_tree(database)
    stayed, went_on = marked_task(database, ids), marked_task(database, ids)
    item_service.start_item(database, ALPHA, went_on, "session-1")
    (bundle, _), = proposal_service.live_proposals(database)
    proposal_service.withdraw(database, HUMAN, bundle.id)
    assert (row(database, stayed).state, row(database, went_on).state) == (State.TODO, State.DOING) and proposal_service.live_proposals(database) == []
