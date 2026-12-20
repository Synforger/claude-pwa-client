"""A question is asked in the form the operator reads it in: what happened since they last touched it, how things stand now, what each candidate would do, and
the recommendation with its reason, in words with no number of a row, hash of a commit, number of a stocktaking or name of a slip. A question asked before the
form was asked for stays as it was, is listed as off the rules for the tab that holds it until it is written again (`rewrite`), and every row of your turn says
what the operator last said about it, read from the record."""
from __future__ import annotations

import pytest

from backend.deck.doors.your_turn import read_your_turn
from backend.deck.refused import Refused
from backend.deck.service import follow_service, item_service, proposal_service, question_service, read_service
from backend.deck.proposal import ProposalWords
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import State
from backend.tests.deck.builders import ESTIMATES, HUMAN, asked_form, build_tree, emptied, project, tab, task

ALPHA = tab("alpha", "tab-alpha")
BETA = tab("beta", "tab-beta")
ASK = dict(question="Which colour?", recommendation="A", candidates=["A", "B"], due="2026-12-31")


def ask(database: DeckDatabase, task_id: int, **more) -> None:
    question_service.ask_item(database, more.pop("writer", ALPHA), task_id, **{**ASK, **asked_form(ASK["candidates"]), **more})


def test_the_form_is_kept_on_the_row_and_in_the_record(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    row = read_service.get_item(database, ids["task"])
    assert (row.since_last, row.now_state, row.outcomes, row.conclusion) == (
        "You said yes on Tuesday; the build has run since.", "The build is green and waits for the release.", ("A goes ahead.", "B goes ahead."),
        "It is the smaller change.")
    written = {name for event in read_service.events_of(database, ids["task"]) for name in event.payload}
    assert {"since_last", "now_state", "outcomes", "conclusion"} <= written


def test_a_question_without_the_form_or_with_unreadable_words_is_refused_and_nothing_is_written(database: DeckDatabase) -> None:
    ids = build_tree(database)
    with pytest.raises(Refused) as bare:
        question_service.ask_item(database, ALPHA, ids["task"], **ASK, conclusion=None, since_last=None, now_state=None, outcomes=[])
    assert bare.value.codes == ["missing_field:since_last", "missing_field:now_state", "missing_field:outcomes", "missing_field:conclusion"]
    with pytest.raises(Refused) as unreadable:
        ask(database, ids["task"], since_last="You said yes to personal#87 and 89af0a9 went in.", outcomes=["A: P3-76 closes.", "B goes ahead."])
    assert unreadable.value.codes == ["unreadable_words:since_last:personal#87,89af0a9", "unreadable_words:outcomes:P3-76"]
    with pytest.raises(Refused) as counted:
        ask(database, ids["task"], outcomes=["A goes ahead."])
    assert counted.value.codes == ["outcomes_per_candidate:1/2"]
    assert read_service.get_item(database, ids["task"]).state is State.TODO


def test_a_question_is_written_again_only_while_the_task_asks_it_and_only_by_the_asker_its_tier_or_the_operator(database: DeckDatabase) -> None:
    ids = build_tree(database)
    with pytest.raises(Refused) as none:
        ask(database, ids["task"], rewrite=True)
    assert none.value.codes == ["not_asking"]
    ask(database, ids["task"])
    with pytest.raises(Refused) as twice:
        ask(database, ids["task"])
    assert twice.value.codes == ["already_asking"]
    with pytest.raises(Refused) as stranger:
        ask(database, ids["task"], writer=BETA, rewrite=True)
    assert stranger.value.codes == ["not_the_asker"]
    ask(database, ids["task"], rewrite=True, since_last="It was asked on Wednesday and not answered.")
    row = read_service.get_item(database, ids["task"])
    assert (row.state, row.waiting_on, row.since_last) == (State.WAITING, "operator", "It was asked on Wednesday and not answered.")


def test_a_question_asked_before_the_form_is_listed_off_the_rules_for_its_tier_until_it_is_written_again(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    assert [one for one in follow_service.rows_off_the_rules(database) if one.where == follow_service.QUESTION_WHERE] == []
    emptied(database, ids["task"], "since_last", "now_state", "conclusion")
    with database.transaction() as connection:
        from backend.deck.store import item_rows
        item_rows.replace(connection, item_rows.get(connection, ids["task"]).with_changes(
            outcomes=(), wait_condition="Move personal#87 over, as in 89af0a9?"))
    (off,) = [one for one in follow_service.rows_off_the_rules(database) if one.where == follow_service.QUESTION_WHERE]
    assert (off.item.id, off.to, off.tier, off.codes) == (ids["task"], "tab-alpha", "alpha", (
        "missing_field:since_last", "missing_field:now_state", "missing_field:outcomes", "missing_field:conclusion",
        "unreadable_words:question:personal#87,89af0a9"))
    assert off.line == f"#{ids['task']} (問い): {', '.join(off.codes)}"
    ask(database, ids["task"], rewrite=True)
    assert [one for one in follow_service.rows_off_the_rules(database) if one.where == follow_service.QUESTION_WHERE] == []


def said_project(database: DeckDatabase, ids: dict) -> int:
    """A project a tab made on the operator's words (their line in its record), and a task of `alpha` with its estimates under it."""
    said = item_service.create_item(database, ALPHA.with_operator_said("start the map project"), project(parent_id=ids["goal"], title="map")).id or 0
    return item_service.create_item(database, ALPHA, task(parent_id=said, title="map task", **ESTIMATES)).id or 0


def test_each_row_says_what_the_operator_last_said_of_it_or_of_the_row_above_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    (entry,) = read_your_turn([("personal", database)])["open"]
    assert entry["last_touch"] is None
    under_said = said_project(database, ids)
    ask(database, under_said)
    (_, entry) = sorted(read_your_turn([("personal", database)])["open"], key=lambda one: one["item"]["id"])
    assert entry["last_touch"]["words"] == "start the map project"
    question_service.answer_question(database, HUMAN, under_said, "A, please")
    ask(database, under_said, since_last="You chose A on Monday.")
    (_, entry) = sorted(read_your_turn([("personal", database)])["open"], key=lambda one: one["item"]["id"])
    assert entry["last_touch"]["words"] == "A, please"


def test_a_bundle_says_what_the_operator_last_said_about_its_rows_and_the_rows_above_them(database: DeckDatabase) -> None:
    ids = build_tree(database)
    words = ProposalWords("why", "renames a task", "the operator asked", "It was asked on Monday.", "The task has no name yet.", "The task is renamed.")
    proposal_service.propose_change(database, ALPHA, ids["task"], {"title": "Renamed"}, proposal="p", words=words)
    (bundle,) = read_your_turn([("personal", database)])["proposals"]
    assert bundle["last_touch"] is None and bundle["since_last"] == "It was asked on Monday." and bundle["if_passed"] == "The task is renamed."
    proposal_service.propose_change(database, ALPHA, said_project(database, ids), {"title": "Renamed too"}, proposal="p")
    (bundle,) = read_your_turn([("personal", database)])["proposals"]
    assert bundle["last_touch"]["words"] == "start the map project"
