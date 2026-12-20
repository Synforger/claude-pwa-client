"""Closing a row that is still provisional: its holder marks it done with the same proof as any row (or cancels it with a reason), the row stays
provisional in the record (`kept_provisional`), its entries are settled so it leaves its bundle (a bundle with nothing left to decide leaves the
screen), and a move of a provisional row to an open state is still the operator's."""
from __future__ import annotations

import pytest

from backend.deck.proposal import ProposalWords
from backend.deck.refused import Refused
from backend.deck.rules.state_moves import move_problems
from backend.deck.service import item_service, proposal_service, read_service
from backend.deck.store import proposal_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, State
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, build_tree, operator_subtask, project, task, tab

ALPHA = tab("alpha", "tab-alpha")
BETA = tab("beta", "tab-beta")
SAID = ALPHA.with_operator_said("put them all back to provisional")
WORDS = ProposalWords("the operator wants to look at each", "puts rows back to provisional", "the operator: put them back", "last", "now", "then")


def move(before, to: State, writer, parent=project(id=2), **changes):
    return move_problems(before, before.with_changes(state=to, **changes), parent, writer)


def provisional(database: DeckDatabase, ids: dict, title: str, proposal: str = "day") -> int:
    """A provisional task of alpha put forward in the bundle `proposal`, with the actuals and the estimates a done is asked for."""
    made = item_service.make_item(database, ALPHA, task(parent_id=ids["project"], title=title, state=State.PROVISIONAL, **ESTIMATES, **ACTUALS),
                                  proposal=proposal, words=WORDS)
    return made.item.id or 0


def live(database: DeckDatabase) -> dict[str, list[int]]:
    return {bundle.name: [item.id for _, item in entries] for bundle, entries in proposal_service.live_proposals(database)}


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def test_the_holder_closes_a_provisional_row_with_the_proof_a_done_is_asked_for_anywhere() -> None:
    row = task(state=State.PROVISIONAL, **ACTUALS)
    assert move(row, State.DONE, tab("alpha"), done_evidence="commit abc") == []
    assert move(row, State.DONE, tab("alpha")) == ["evidence_required"]
    assert move(row, State.DONE, tab("beta"), done_evidence="x") == ["not_the_closer:task"]
    assert move(row.with_changes(waiting_on="the client"), State.DONE, tab("alpha"), done_evidence="x") == ["waiting_on_left"]
    assert move(row, State.CANCELLED, tab("beta"), cancel_reason="mistake") == []
    assert move(row, State.CANCELLED, tab("alpha")) == ["cancel_reason_required"]


def test_a_provisional_row_still_goes_to_an_open_state_only_by_the_operators_hand() -> None:
    row = task(state=State.PROVISIONAL, **ACTUALS)
    for state in (State.TODO, State.DOING, State.WAITING, State.SOMEDAY):
        assert move(row, state, tab("alpha")) == ["operator_only:confirm_provisional"]


def test_a_row_that_needs_a_human_answer_is_not_closed_provisional_without_the_operators_quote() -> None:
    row = operator_subtask(state=State.PROVISIONAL, needs_human=True)
    assert move(row, State.DONE, tab("alpha", "tab-alpha"), parent=task(id=3)) == ["human_answer_required"]


def test_a_done_provisional_row_leaves_its_bundle_and_the_record_says_it_stayed_provisional(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first, second = provisional(database, ids, "first"), provisional(database, ids, "second")
    done = item_service.move_state(database, ALPHA, first, State.DONE, evidence="commit abc https://example.test/proof")
    assert done.item.state is State.DONE and live(database) == {"day": [second]}
    last = [event for event in read_service.events_of(database, first) if event.kind is EventKind.STATE_CHANGED][-1]
    assert last.payload == {"from": "provisional", "to": "done", "kept_provisional": True}
    with database.reading() as connection:
        assert all(entry.settled_at for entry in proposal_rows.all_entries(connection) if entry.item_id == first)


def test_a_bundle_whose_entries_are_all_closed_provisional_leaves_the_screen(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first, second = provisional(database, ids, "first"), provisional(database, ids, "second")
    item_service.move_state(database, ALPHA, first, State.DONE, evidence="commit abc https://example.test/proof")
    item_service.move_state(database, ALPHA, second, State.CANCELLED, reason="done elsewhere, taken back")
    assert live(database) == {}
    assert read_service.get_item(database, second).state is State.CANCELLED


def test_a_row_put_back_to_provisional_is_closed_the_same_way_and_leaves_the_new_bundle(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="was open", **ESTIMATES, **ACTUALS)).id or 0
    proposal_service.put_back(database, SAID, [number], proposal="back", words=WORDS, book="personal")
    assert live(database) == {"back": [number]}
    item_service.move_state(database, ALPHA, number, State.DONE, evidence="commit abc https://example.test/proof")
    assert live(database) == {} and read_service.get_item(database, number).state is State.DONE


def test_a_done_provisional_row_is_refused_to_a_tab_that_does_not_hold_it_and_nothing_is_written(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = provisional(database, ids, "first")
    assert codes(lambda: item_service.move_state(database, BETA, number, State.DONE, evidence="x https://example.test/proof")) == ["not_the_closer:task"]
    assert codes(lambda: item_service.move_state(database, ALPHA, number, State.DONE)) == ["evidence_required"]
    assert read_service.get_item(database, number).state is State.PROVISIONAL and live(database) == {"day": [number]}


def test_the_operator_may_close_a_provisional_row_too_and_a_done_one_can_be_taken_up_again(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = provisional(database, ids, "first")
    item_service.move_state(database, HUMAN, number, State.DONE, evidence="seen https://example.test/proof")
    assert item_service.move_state(database, ALPHA, number, State.DOING).item.state is State.DOING and live(database) == {}
