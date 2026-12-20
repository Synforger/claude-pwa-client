"""A standing row (one with a `permanent_key`) is closed, by a cancel or by the operator's decision of a proposal to cancel it, once no
open row is left below it; while one is, the refusal stays. A closed standing row is not made again: no code of the running backend
makes one, and the reads (`mine`, the operator's turn) do not show it."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from backend.deck.doors.your_turn import read_your_turn
from backend.deck.item import Item
from backend.deck.proposal import ProposalWords
from backend.deck.refused import Refused
from backend.deck.sample import legacy_standing
from backend.deck.service import item_service, proposal_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, State
from backend.tests.deck.builders import HUMAN, tab

ALPHA = tab("alpha", "tab-alpha")
WORDS = ProposalWords("closes the standing rows", "Deck makes no standing row now", "the operator asked to tidy them", "last", "now", "then")
BACKEND = Path(__file__).resolve().parents[2]


def made_standing(database: DeckDatabase) -> tuple[legacy_standing.StandingRows, int]:
    """A tab's three standing rows (the goal confirmed) and one open question of the operator under the waiting task."""
    rows = legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha")
    item_service.move_state(database, HUMAN, rows.goal_id, State.TODO)
    question = Item(title="Spend?", counterpart_tab="tab-alpha", needs_human=True, due="2026-12-15", recommendation="yes",
                    candidates=("yes", "no"), done_condition="decided")
    return rows, legacy_standing.add_decision_without_parent(database, ALPHA, tab_name="deck", tier_id="alpha", item=question).id or 0


def decide_cancel(database: DeckDatabase, item_id: int, name: str) -> proposal_service.Decision:
    proposal_service.propose_change(database, ALPHA, item_id, {"cancel": "standing rows are closed"}, proposal=name, words=WORDS)
    (bundle, _), = proposal_service.live_proposals(database)
    return proposal_service.decide(database, HUMAN, bundle.id)


def test_the_operator_decides_a_proposal_to_cancel_a_standing_task_once_nothing_is_open_below_it(database: DeckDatabase) -> None:
    rows, question = made_standing(database)
    item_service.move_state(database, HUMAN, question, State.CANCELLED, reason="asked again under a real task")
    assert decide_cancel(database, rows.waiting_task_id, "tidy").settled == 1
    assert read_service.get_item(database, rows.waiting_task_id).state is State.CANCELLED


def test_a_proposal_to_cancel_a_standing_task_with_an_open_question_below_is_refused_and_writes_nothing(database: DeckDatabase) -> None:
    rows, question = made_standing(database)
    with pytest.raises(Refused) as refused:
        decide_cancel(database, rows.waiting_task_id, "tidy")
    assert refused.value.codes == ["permanent_cannot_close"]
    assert read_service.get_item(database, rows.waiting_task_id).state is State.DOING
    assert read_service.get_item(database, question).state is State.TODO


def test_a_tab_cancels_its_standing_task_by_itself_when_nothing_is_open_below_it(database: DeckDatabase) -> None:
    rows = legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha")
    assert item_service.move_state(database, ALPHA, rows.waiting_task_id, State.CANCELLED, reason="standing rows are closed").item.state is State.CANCELLED


def test_after_all_three_are_closed_no_read_shows_them_and_nothing_makes_them_again(database: DeckDatabase) -> None:
    rows, question = made_standing(database)
    for item_id in (question, rows.waiting_task_id, rows.project_id, rows.goal_id):
        item_service.move_state(database, HUMAN, item_id, State.CANCELLED, reason="standing rows are closed")
    count = len(read_service.list_items(database))
    assert read_service.list_mine(database, "alpha") == []
    assert read_service.list_assigned(database, OPERATOR) == []
    assert read_your_turn([("personal", database)])["count"] == 0
    assert len(read_service.list_items(database)) == count


def test_no_code_of_the_running_backend_makes_a_standing_row() -> None:
    """Only the samples and the tests call `legacy_standing`; a call from anywhere else would make the rows again after they were closed."""
    found = subprocess.run(["git", "grep", "-l", "-e", "legacy_standing", "-e", "checked_insert(.*standing=True", "--", "*.py"],
                           cwd=BACKEND, capture_output=True, text=True, check=False).stdout.split()
    assert [name for name in found if not name.startswith(("deck/sample/", "tests/"))] == []
