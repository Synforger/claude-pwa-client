"""A provisional row waits for the operator and is taken up by nobody: the standing goal a tab's first call makes is provisional and shows in
the operator's turn once, `mine` and `order` leave provisional rows out and count them, and a tab takes back a bundle that holds a goal."""
from __future__ import annotations

from datetime import date

import pytest

from backend.cli import deck_text
from backend.deck.doors.proposal_view import proposals_json
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.item import Item
from backend.deck.proposal import ProposalWords
from backend.deck.refused import Refused
from backend.deck.rules.priority_order import priority_order
from backend.deck.service import item_service, proposal_service, read_service
from backend.deck.sample import legacy_standing
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, State
from backend.tests.deck.builders import HUMAN, build_tree, goal, project, tab, task

PLAN_WORDS = ProposalWords("the goals the operator named", "puts the goals forward", "the operator listed them", "last", "now", "then")

ALPHA = tab("alpha", "tab-alpha")
BETA = tab("beta", "tab-beta")
TODAY = date(2026, 12, 12)


def standing(database: DeckDatabase, writer=ALPHA, tab_name: str = "deck", tier: str = "alpha") -> legacy_standing.StandingRows:
    return legacy_standing.ensure_standing_rows(database, writer, tab_name=tab_name, tier_id=tier)


def titles(items) -> list[str]:
    return [item.title for item in items]


# --- the standing goal is provisional (H5) ---


def test_the_standing_goal_is_made_provisional_and_the_standing_project_and_task_are_not(database: DeckDatabase) -> None:
    rows = standing(database)
    states = [read_service.get_item(database, row_id).state for row_id in (rows.goal_id, rows.project_id, rows.waiting_task_id)]
    assert states == [State.PROVISIONAL, State.TODO, State.DOING]


def test_the_provisional_standing_goal_is_no_proposal_and_adds_nothing_to_the_operators_turn(database: DeckDatabase) -> None:
    rows = standing(database)
    standing(database, BETA, "client", "beta")
    assert read_service.get_item(database, rows.goal_id).state is State.PROVISIONAL
    assert proposals_json("personal", database, read_service.list_items(database), {}) == []
    assert read_your_turn([("personal", database)])["count"] == 0
    item_service.move_state(database, HUMAN, rows.goal_id, State.TODO)
    assert read_your_turn([("personal", database)])["proposals"] == []


def test_a_confirmed_standing_goal_is_not_made_provisional_again_by_a_later_ask(database: DeckDatabase) -> None:
    rows = standing(database)
    item_service.move_state(database, HUMAN, rows.goal_id, State.TODO)
    standing(database, BETA, "client", "beta")
    assert standing(database).goal_id == rows.goal_id
    assert read_service.get_item(database, rows.goal_id).state is State.TODO


def test_a_goal_that_is_already_there_in_any_state_is_found_as_it_is(database: DeckDatabase) -> None:
    rows = standing(database)
    item_service.move_state(database, HUMAN, rows.goal_id, State.TODO)
    item_service.move_state(database, HUMAN, rows.goal_id, State.DOING)
    assert standing(database, BETA, "client", "beta").goal_id == rows.goal_id
    assert read_service.get_item(database, rows.goal_id).state is State.DOING


def test_under_a_provisional_goal_the_standing_rows_of_the_tab_work_as_before(database: DeckDatabase) -> None:
    rows = standing(database)
    assert read_service.get_item(database, rows.goal_id).state is State.PROVISIONAL
    assert [item.id for item, _ in read_service.list_mine(database, "alpha")] == [rows.waiting_task_id]
    question = Item(title="Spend?", counterpart_tab="tab-alpha", needs_human=True, due="2026-12-15", recommendation="yes",
                    candidates=("yes", "no"), done_condition="decided")
    made = legacy_standing.add_decision_without_parent(database, ALPHA, tab_name="deck", tier_id="alpha", item=question)
    assert (made.parent_id, made.assignee, made.state) == (rows.waiting_task_id, OPERATOR, State.TODO)
    assert [row["item"]["id"] for row in read_your_turn([("personal", database)])["open"]] == [made.id]
    task_made = item_service.create_item(database, ALPHA, task(parent_id=rows.project_id, title="daily", assignee="alpha"))
    assert task_made.state is State.TODO


def test_a_tab_cannot_confirm_the_standing_goal_and_the_operator_can(database: DeckDatabase) -> None:
    rows = standing(database)
    with pytest.raises(Refused) as refused:
        item_service.move_state(database, ALPHA, rows.goal_id, State.TODO)
    assert refused.value.codes == ["operator_only:confirm_provisional"]
    assert item_service.move_state(database, HUMAN, rows.goal_id, State.TODO).item.state is State.TODO


def test_the_standing_goal_cannot_be_cancelled_while_rows_are_open_below_it_even_while_it_is_provisional(database: DeckDatabase) -> None:
    rows = standing(database)
    with pytest.raises(Refused) as refused:
        item_service.move_state(database, ALPHA, rows.goal_id, State.CANCELLED, reason="no")
    assert refused.value.codes == ["permanent_cannot_close"]


# --- mine and order leave the provisional rows out (H15) ---


def provisional_task(database: DeckDatabase, parent: int, title: str) -> int:
    return item_service.create_item(database, ALPHA, task(parent_id=parent, title=title, state=State.PROVISIONAL, due="2026-12-10")).id or 0


def test_order_leaves_a_provisional_task_out_and_the_rest_keep_their_order(database: DeckDatabase) -> None:
    ids = build_tree(database)
    provisional_task(database, ids["project"], "maybe")
    after = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="later", due="2026-12-19")).id
    order = priority_order(read_service.list_items(database), [], TODAY)
    assert titles(order) == ["task", "later"] and after in {item.id for item in order}
    assert [item.title for item in read_service.ordered_items(database, today=TODAY)] == ["task", "later"]


def test_mine_leaves_the_provisional_rows_out_and_counts_them(database: DeckDatabase) -> None:
    ids = build_tree(database)
    provisional_task(database, ids["project"], "maybe 1")
    provisional_task(database, ids["project"], "maybe 2")
    assert titles(item for item, _ in read_service.list_mine(database, "alpha")) == ["task"]
    assert read_service.count_provisional_mine(database, "alpha") == 2
    assert read_service.count_provisional_mine(database, "nobody") == 0
    assert read_service.count_provisional_open(database) == 2


def test_the_count_of_mine_holds_the_provisional_rows_the_way_mine_holds_a_row(database: DeckDatabase) -> None:
    """A provisional task is held by its assignee and by the owner of the project it is under, like any other row."""
    ids = build_tree(database)
    item_service.create_item(database, BETA, task(parent_id=ids["project"], title="beta in alpha's project", assignee="beta", state=State.PROVISIONAL, due="2026-12-10"))
    other = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], title="beta project", owner="beta")).id
    item_service.create_item(database, BETA, task(parent_id=other, title="beta's own", assignee="beta", state=State.PROVISIONAL, due="2026-12-10"))
    assert read_service.count_provisional_mine(database, "alpha") == 1
    assert read_service.count_provisional_mine(database, "beta") == 2


def test_the_command_prints_one_last_line_with_how_many_were_left_out() -> None:
    body = {"items": [{"book": "personal", "id": 3, "level": "task", "state": "todo", "title": "T", "assignee": "alpha"}], "provisional_count": 3}
    lines = deck_text.waiting_rows_text(body, "none").splitlines()
    assert len(lines) == 2 and lines[0].startswith("personal#3") and lines[1].startswith("仮 3 件")
    assert deck_text.waiting_rows_text({**body, "provisional_count": 0}, "none") == lines[0]
    assert deck_text.waiting_rows_text({"items": [], "provisional_count": 2}, "none").splitlines() == ["none", lines[1].replace("3", "2")]


# --- a tab takes back a bundle that holds a goal (H11) ---


def test_a_tab_takes_back_a_bundle_that_holds_a_provisional_goal_and_a_project_under_it(database: DeckDatabase) -> None:
    made = item_service.make_item(database, ALPHA, goal(state=State.PROVISIONAL, title="Maybe a goal"), proposal="plan", words=PLAN_WORDS)
    item_service.make_item(database, ALPHA, project(parent_id=made.item.id, title="Maybe a project", state=State.PROVISIONAL), proposal="plan", words=PLAN_WORDS)
    (bundle, _), = proposal_service.live_proposals(database)
    assert proposal_service.withdraw(database, ALPHA, bundle.id) == 2
    assert [item.state for item in read_service.list_items(database)] == [State.CANCELLED, State.CANCELLED]
    assert proposal_service.live_proposals(database) == []


def test_another_tab_still_cannot_take_the_bundle_back(database: DeckDatabase) -> None:
    item_service.make_item(database, ALPHA, goal(state=State.PROVISIONAL), proposal="plan", words=PLAN_WORDS)
    (bundle, _), = proposal_service.live_proposals(database)
    with pytest.raises(Refused) as refused:
        proposal_service.withdraw(database, BETA, bundle.id)
    assert refused.value.codes == ["not_the_proposer"]


def test_a_goal_that_is_confirmed_is_still_the_operators_to_close(database: DeckDatabase) -> None:
    made = item_service.make_item(database, ALPHA, goal(state=State.PROVISIONAL), proposal="plan", words=PLAN_WORDS).item
    item_service.move_state(database, HUMAN, made.id, State.TODO)
    with pytest.raises(Refused) as refused:
        item_service.move_state(database, ALPHA, made.id, State.CANCELLED, reason="no")
    assert refused.value.codes == ["operator_only:close_goal"]
    assert item_service.move_state(database, ALPHA, item_service.make_item(database, ALPHA, goal(state=State.PROVISIONAL, title="other")).item.id,
                                   State.CANCELLED, reason="no").item.state is State.CANCELLED
