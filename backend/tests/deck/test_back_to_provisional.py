"""Putting open rows back to provisional: it runs on the operator's words only, by any tab that carries them (whichever tier holds the rows), many rows in
one transaction, into the bundle of each tier that holds rows; only the state moves, the entry keeps the state the row was in so that confirming writes it back, a row that is closed cannot go back, a
withdrawn bundle restores the rows, the questions under a row that went back stay on the operator's turn, and `mine` names the rows that went
back from `doing`."""
from __future__ import annotations

import pytest

from backend.deck.doors.your_turn import read_your_turn
from backend.deck.item import Item
from backend.deck.proposal import EntryKind, ProposalWords
from backend.deck.refused import Refused
from backend.deck.service import item_service, proposal_service, question_service, read_service
from backend.deck.service.item_insert import insert_with_record
from backend.deck.store import proposal_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, State
from backend.tests.deck.builders import ESTIMATES, HUMAN, asked_form, build_tree, operator_subtask, project, tab, task

ALPHA = tab("alpha", "tab-alpha")
BETA = tab("beta", "tab-beta")
SAID = ALPHA.with_operator_said("put them all back to provisional")
WORDS = ProposalWords("the operator wants to look at each", "puts the rows back to provisional", "the operator: put them all back", "last", "now", "then")


def row(database: DeckDatabase, item_id: int) -> Item:
    found = read_service.get_item(database, item_id)
    assert found is not None
    return found


def same_but_state(left: Item, right: Item) -> bool:
    """Whether two rows are the same in everything but the state and the time of the last write."""
    return left.with_changes(state=State.TODO, updated_at="") == right.with_changes(state=State.TODO, updated_at="")


def made(database: DeckDatabase, ids: dict, state: State, **fields) -> int:
    """A task of alpha in `state` (a row that waits names whom it waits on), made through the service and moved there."""
    fields = {"waiting_on": "someone", "next_check": "2026-12-23"} if state is State.WAITING else {}
    base = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title=f"in {state.value}", **ESTIMATES, **fields)).id or 0
    if state is not State.TODO:
        item_service.move_state(database, ALPHA, base, state)
    return base


def back(database: DeckDatabase, item_ids: list[int], *, writer=SAID, proposal: str | None = "back", words: ProposalWords | None = WORDS):
    return proposal_service.put_back(database, writer, item_ids, proposal=proposal, words=words, book="personal")


def test_confirming_a_row_that_went_back_writes_the_state_it_was_in_and_changes_nothing_else(database: DeckDatabase) -> None:
    ids = build_tree(database)
    states = (State.TODO, State.DOING, State.WAITING, State.SOMEDAY)
    rows = {state: made(database, ids, state) for state in states}
    before = {state: row(database, number) for state, number in rows.items()}
    done = back(database, list(rows.values()))
    assert sorted(done.moved) == sorted(rows.values()) and done.already == ()
    for state, number in rows.items():
        assert row(database, number).state is State.PROVISIONAL and same_but_state(row(database, number), before[state])
    (bundle, entries), = proposal_service.live_proposals(database)
    assert bundle.name == "back" and len(entries) == 4 and all(entry.kind is EntryKind.ADD for entry, _ in entries)
    decision = proposal_service.decide(database, HUMAN, bundle.id)
    assert (decision.settled, decision.left) == (4, 0)
    for state, number in rows.items():
        assert row(database, number).state is state and same_but_state(row(database, number), before[state])
    assert proposal_service.live_proposals(database) == []


def test_the_number_the_parent_the_dates_and_the_record_stay_and_the_record_says_it_went_back(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = made(database, ids, State.DOING)
    kept = row(database, number)
    back(database, [number])
    after = row(database, number)
    assert (after.id, after.parent_id, after.title, after.done_condition, after.due, after.assignee, after.owner, after.position) == (
        kept.id, kept.parent_id, kept.title, kept.done_condition, kept.due, kept.assignee, kept.owner, kept.position)
    from backend.deck.store import event_log
    with database.reading() as connection:
        lines = [event for event in event_log.read(connection, number) if event.kind is EventKind.STATE_CHANGED]
    assert lines[-1].payload["from"] == "doing" and lines[-1].payload["to"] == "provisional" and lines[-1].payload["back_to_provisional"] is True
    assert lines[-1].payload["proposal"] == "back" and lines[-1].payload["operator_said"] == "put them all back to provisional"


def test_a_write_with_no_words_of_the_operator_is_refused_and_nothing_moves(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = made(database, ids, State.TODO)
    with pytest.raises(Refused) as caught:
        back(database, [number], writer=ALPHA)
    assert "needs_approval:back_to_provisional" in caught.value.codes
    assert row(database, number).state is State.TODO and proposal_service.live_proposals(database) == []


def test_a_done_or_cancelled_row_cannot_go_back_and_the_whole_call_is_refused_naming_every_row(database: DeckDatabase) -> None:
    ids = build_tree(database)
    open_row = made(database, ids, State.TODO)
    done = made(database, ids, State.DOING)
    item_service.move_state(database, ALPHA, done, State.DONE, evidence="proof https://example.test/proof", filled=dict(actual_head_pct=1.0, actual_children_pct=1.0, actual_hours=1.0))
    gone = made(database, ids, State.TODO)
    item_service.move_state(database, ALPHA, gone, State.CANCELLED, reason="no longer needed")
    with pytest.raises(Refused) as caught:
        back(database, [open_row, done, gone])
    assert caught.value.codes == ["back_row_closed"] and caught.value.rows["back_row_closed"] == [f"personal#{done}", f"personal#{gone}"]
    assert row(database, open_row).state is State.TODO and proposal_service.live_proposals(database) == []


def test_a_tab_that_carries_the_operators_words_puts_back_the_rows_of_a_tier_that_is_not_its_own_and_any_tab_may_for_a_goal(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = made(database, ids, State.TODO)
    other = BETA.with_operator_said("go")
    assert back(database, [number], writer=other).moved == (number,)
    assert back(database, [ids["goal"]], writer=other).moved == (ids["goal"],)
    assert back(database, [ids["project"]]).moved == (ids["project"],)


def test_a_tab_without_the_operators_words_puts_back_no_row_of_any_tier_and_nothing_moves(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = made(database, ids, State.TODO)
    for writer in (BETA, ALPHA):
        with pytest.raises(Refused) as caught:
            back(database, [number], writer=writer)
        assert caught.value.codes == ["needs_approval:back_to_provisional"]
    assert row(database, number).state is State.TODO and proposal_service.live_proposals(database) == []


def test_rows_of_several_tiers_go_into_one_bundle_for_each_tier_with_the_same_name_and_texts_and_the_record_keeps_who_put_them_back(database: DeckDatabase) -> None:
    ids = build_tree(database)
    alpha_task = made(database, ids, State.DOING)
    beta_project = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], title="beta's", owner="beta")).id or 0
    beta_task = item_service.create_item(database, BETA, task(parent_id=beta_project, title="beta's task", assignee="beta", **ESTIMATES)).id or 0
    putter = tab("gamma", "tab-gamma").with_operator_said("put every row back")
    done = back(database, [beta_task, alpha_task, beta_project, ids["goal"]], writer=putter)
    assert done.moved == (beta_task, alpha_task, beta_project, ids["goal"]) and len(done.proposals) == 3
    found = {bundle.tier: ([item.id for _, item in entries], bundle) for bundle, entries in proposal_service.live_proposals(database)}
    assert {tier: ids_ for tier, (ids_, _) in found.items()} == {"alpha": [alpha_task], "beta": [beta_task, beta_project], "gamma": [ids["goal"]]}
    assert {(bundle.name, bundle.summary, bundle.reason, bundle.context) for _, bundle in found.values()} == {("back", WORDS.summary, WORDS.reason, WORDS.context)}
    from backend.deck.store import event_log
    with database.reading() as connection:
        line = [event for event in event_log.read(connection, alpha_task) if event.kind is EventKind.STATE_CHANGED][-1]
    assert line.payload["by_tier"] == "gamma" and line.payload["operator_said"] == "put every row back"
    for bundle, _ in proposal_service.live_proposals(database):
        proposal_service.decide(database, HUMAN, bundle.id)
    assert (row(database, alpha_task).state, row(database, beta_task).state) == (State.DOING, State.TODO)


def test_a_second_call_of_the_same_name_comes_into_the_bundle_of_each_tier_that_is_there_and_needs_no_texts_for_them(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first, second = made(database, ids, State.TODO), made(database, ids, State.TODO)
    putter = tab("gamma", "tab-gamma").with_operator_said("go")
    opened = back(database, [first], writer=putter).proposal
    assert back(database, [second], writer=putter, words=None).proposal == opened


def test_a_row_that_is_provisional_already_is_left_and_told_and_a_standing_row_is_refused(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = made(database, ids, State.TODO)
    first = back(database, [number])
    again = back(database, [number])
    assert (again.moved, again.already, again.proposal) == ((), (number,), None) and first.moved == (number,)


def test_a_new_bundle_needs_its_six_texts_and_a_bundle_that_is_there_needs_none(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first, second = made(database, ids, State.TODO), made(database, ids, State.TODO)
    with pytest.raises(Refused) as caught:
        back(database, [first], words=None)
    assert set(caught.value.codes) == {"proposal_summary_missing", "proposal_reason_missing", "proposal_context_missing", "proposal_since_last_missing",
                                    "proposal_now_state_missing", "proposal_if_passed_missing"}
    opened = back(database, [first]).proposal
    assert back(database, [second], words=None).proposal == opened


def test_hundreds_of_rows_go_back_in_one_call_into_one_bundle(database: DeckDatabase) -> None:
    ids = build_tree(database)
    numbers = [item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title=f"row {n}")).id or 0 for n in range(300)]
    done = back(database, numbers)
    assert len(done.moved) == 300 and len(proposal_service.live_proposals(database)) == 1
    assert len(proposal_service.live_proposals(database)[0][1]) == 300


def test_the_operator_decides_one_entry_at_a_time_and_each_goes_back_to_its_own_state(database: DeckDatabase) -> None:
    ids = build_tree(database)
    doing, todo = made(database, ids, State.DOING), made(database, ids, State.TODO)
    done = back(database, [doing, todo])
    entries = {entry.item_id: entry for entry, _ in proposal_service.live_proposals(database)[0][1]}
    proposal_service.decide_entry(database, HUMAN, done.proposal.id, entries[doing].id)
    assert (row(database, doing).state, row(database, todo).state) == (State.DOING, State.PROVISIONAL)
    proposal_service.decide_entry(database, HUMAN, done.proposal.id, entries[todo].id)
    assert row(database, todo).state is State.TODO


def test_a_tab_decides_the_bundle_only_on_the_operators_words(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = made(database, ids, State.DOING)
    done = back(database, [number])
    proposal_service.decide(database, SAID, done.proposal.id)
    assert row(database, number).state is State.DOING


def test_withdrawing_the_bundle_puts_the_rows_back_to_the_state_they_were_in_and_does_not_cancel_them(database: DeckDatabase) -> None:
    ids = build_tree(database)
    doing, todo = made(database, ids, State.DOING), made(database, ids, State.TODO)
    done = back(database, [doing, todo])
    taken = proposal_service.withdraw(database, ALPHA, done.proposal.id)
    assert taken == 2 and (row(database, doing).state, row(database, todo).state) == (State.DOING, State.TODO)
    assert proposal_service.live_proposals(database) == []


def test_a_row_that_was_confirmed_from_an_earlier_bundle_is_in_the_new_bundle_only(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = item_service.make_item(database, ALPHA, task(parent_id=ids["project"], title="made provisional", state=State.PROVISIONAL, **ESTIMATES),
                                    proposal="first", words=WORDS).item.id or 0
    item_service.move_state(database, HUMAN, number, State.DOING)
    assert proposal_service.live_proposals(database) == []
    back(database, [number], proposal="second")
    found = {bundle.name: [item.id for _, item in entries] for bundle, entries in proposal_service.live_proposals(database)}
    assert found == {"second": [number]}
    proposal_service.decide(database, HUMAN, proposal_service.live_proposals(database)[0][0].id)
    assert row(database, number).state is State.DOING


@pytest.mark.parametrize("change_first", [True, False])
def test_a_row_in_a_move_bundle_and_in_a_back_bundle_is_decided_in_either_order(database: DeckDatabase, change_first: bool) -> None:
    ids = build_tree(database)
    other_project = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], title="other project")).id or 0
    number = made(database, ids, State.DOING)
    proposal_service.propose_change(database, ALPHA, number, {"parent_id": other_project}, proposal="move", words=WORDS)
    back(database, [number], proposal="back")
    bundles = {bundle.name: (bundle, entries) for bundle, entries in proposal_service.live_proposals(database)}
    assert set(bundles) == {"move", "back"}
    order = ["move", "back"] if change_first else ["back", "move"]
    for name in order:
        proposal_service.decide(database, HUMAN, bundles[name][0].id)
    after = row(database, number)
    assert (after.state, after.parent_id) == (State.DOING, other_project) and proposal_service.live_proposals(database) == []


def test_a_request_assigned_to_the_operator_goes_back_and_confirming_it_writes_back_its_state_its_recommendation_and_its_candidates(database: DeckDatabase) -> None:
    ids = build_tree(database)
    request = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"], title="asks the operator")).id or 0
    before = row(database, request)
    done = back(database, [request])
    assert done.moved == (request,) and done.kept == () and row(database, request).state is State.PROVISIONAL
    proposal_service.decide(database, HUMAN, done.proposal.id)
    after = row(database, request)
    assert after.state is before.state and after.with_changes(updated_at="") == before.with_changes(updated_at="")
    assert (after.recommendation, after.candidates, after.assignee) == ("yes", ("yes", "no"), "operator")


def test_only_a_task_asked_with_ask_stays_on_the_operators_turn_and_a_row_that_only_waits_for_the_operators_hand_goes_back(database: DeckDatabase) -> None:
    ids = build_tree(database)
    asked = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="asked", **ESTIMATES)).id or 0
    question_service.ask_item(database, ALPHA, asked, question="Which?", recommendation="A", candidates=["A", "B"], due="2026-12-24", **asked_form(["A", "B"]))
    dated = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="dated", **ESTIMATES)).id or 0
    question_service.ask_item(database, ALPHA, dated, question="When?", recommendation="A", candidates=["A"], due="2026-12-24", **asked_form(["A"]))
    bare = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="bare", waiting_on="operator", state=State.WAITING,
                                                         wait_condition="the operator's hand", next_check="2026-12-23", **ESTIMATES)).id or 0
    done = back(database, [asked, dated, bare])
    assert (done.moved, done.kept) == ((bare,), (asked, dated))
    assert (row(database, bare).state, row(database, asked).state) == (State.PROVISIONAL, State.WAITING)
    proposal_service.decide(database, HUMAN, done.proposal.id)
    assert row(database, bare).state is State.WAITING and row(database, bare).waiting_on == "operator"


def test_a_question_under_a_row_that_went_back_stays_on_the_operators_turn_with_its_day_and_is_not_put_back_itself(database: DeckDatabase) -> None:
    ids = build_tree(database)
    question_service.ask_item(database, ALPHA, ids["task"], question="Which colour?", recommendation="A", candidates=["A", "B"], due="2026-12-24", **asked_form(["A", "B"]))
    done = back(database, [ids["project"], ids["task"]])
    assert done.moved == (ids["project"],) and done.kept == (ids["task"],)
    turn = read_your_turn([("personal", database)])
    asked = [entry["item"] for entry in turn["open"]]
    assert [(item["id"], item["state"], item["question_due"]) for item in asked] == [(ids["task"], "waiting", "2026-12-24")]
    assert row(database, ids["project"]).state is State.PROVISIONAL


def test_mine_holds_the_rows_that_went_back_as_the_rows_they_were_and_names_them_with_the_state_they_went_back_from(database: DeckDatabase) -> None:
    ids = build_tree(database)
    doing, todo = made(database, ids, State.DOING), made(database, ids, State.TODO)
    back(database, [doing, todo])
    assert {item.id for item, _ in read_service.list_mine(database, "alpha")} >= {doing, todo}
    assert {(item.id, state) for item, state in read_service.list_back_marked_mine(database, "alpha")} == {(doing, State.DOING), (todo, State.TODO)}
    assert read_service.count_provisional_mine(database, "alpha") == 0
    proposal_service.decide(database, HUMAN, proposal_service.live_proposals(database)[0][0].id)
    assert read_service.list_back_marked_mine(database, "alpha") == []
    assert {item.id for item, _ in read_service.list_mine(database, "alpha")} >= {doing, todo}


def test_a_tab_cannot_move_a_row_to_provisional_by_the_ordinary_move(database: DeckDatabase) -> None:
    ids = build_tree(database)
    number = made(database, ids, State.TODO)
    with pytest.raises(Refused) as caught:
        item_service.move_state(database, SAID, number, State.PROVISIONAL)
    assert caught.value.codes == ["move_not_allowed:todo>provisional"]


def test_the_entries_the_screen_reads_say_the_state_a_row_goes_back_to(database: DeckDatabase) -> None:
    from backend.deck.doors.proposal_view import proposals_json

    ids = build_tree(database)
    number = made(database, ids, State.DOING)
    back(database, [number])
    shown = proposals_json("personal", database, read_service.list_items(database), {})
    assert [entry["back_to"] for entry in shown[0]["entries"]] == ["doing"]
    with database.reading() as connection:
        assert [entry.changes for entry in proposal_rows.all_entries(connection) if entry.item_id == number] == [{"back_to": "doing"}]


def test_an_old_task_with_no_parent_goes_back_and_is_confirmed_where_it_is_and_a_provisional_task_still_needs_its_project(database: DeckDatabase) -> None:
    ids = build_tree(database)
    with database.transaction() as connection:
        old = insert_with_record(connection, database.stamp(), HUMAN, task(parent_id=None, title="old", **ESTIMATES)).id or 0
    done = back(database, [old])
    assert done.moved == (old,) and row(database, old).state is State.PROVISIONAL and row(database, old).parent_id is None
    (bundle, _), = proposal_service.live_proposals(database)
    proposal_service.decide(database, HUMAN, bundle.id)
    assert row(database, old).state is State.TODO and row(database, old).parent_id is None
    with pytest.raises(Refused) as bare:
        item_service.make_item(database, ALPHA, task(parent_id=None, title="new", state=State.PROVISIONAL), proposal="map", words=WORDS)
    assert bare.value.codes == ["missing_field:parent"]
    with pytest.raises(Refused) as under_task:
        item_service.make_item(database, ALPHA, task(parent_id=ids["task"], title="new", state=State.PROVISIONAL), proposal="map", words=WORDS)
    assert under_task.value.codes == ["parent_must_be:project_or_goal_or_milestone"]
