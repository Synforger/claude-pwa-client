"""The rows `mine` gives a tier: the rows assigned to it and the tasks under a project it owns, each with how it holds the row."""
from __future__ import annotations

from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import Holding, State
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, goal, project, subtask, tab, task

ALPHA = tab("alpha")
BETA = tab("beta")
BOTH = (Holding.ASSIGNEE, Holding.OWNER)


def held(database: DeckDatabase, tier: str) -> dict[str, tuple[Holding, ...]]:
    return {item.title: how for item, how in read_service.list_mine(database, tier)}


def tree(database: DeckDatabase) -> dict[str, int]:
    """A goal; a project of alpha with a task of beta, a task of alpha, and a task of nobody; a project of beta with a task of beta
    and a task of alpha."""
    top = item_service.create_item(database, HUMAN, goal()).id
    mine = item_service.create_item(database, HUMAN, project(parent_id=top, title="alpha project", owner="alpha")).id
    theirs = item_service.create_item(database, HUMAN, project(parent_id=top, title="beta project", owner="beta")).id
    make = lambda parent, title, assignee: item_service.create_item(  # noqa: E731
        database, HUMAN, task(parent_id=parent, title=title, assignee=assignee, **ESTIMATES)).id
    return {"top": top, "mine": mine, "theirs": theirs,
            "beta task in mine": make(mine, "beta task in mine", "beta"), "alpha task in mine": make(mine, "alpha task in mine", "alpha"),
            "beta task in theirs": make(theirs, "beta task in theirs", "beta"), "alpha task in theirs": make(theirs, "alpha task in theirs", "alpha")}


def test_a_tier_holds_the_rows_assigned_to_it_and_the_tasks_under_a_project_it_owns_and_says_which(database: DeckDatabase) -> None:
    tree(database)
    assert held(database, "alpha") == {"alpha task in mine": BOTH, "beta task in mine": (Holding.OWNER,),
                                       "alpha task in theirs": (Holding.ASSIGNEE,)}
    assert held(database, "beta") == {"beta task in theirs": BOTH, "alpha task in theirs": (Holding.OWNER,),
                                      "beta task in mine": (Holding.ASSIGNEE,)}


def test_the_project_and_the_goal_themselves_and_the_subtasks_are_not_held_by_owning(database: DeckDatabase) -> None:
    ids = tree(database)
    item_service.create_item(database, HUMAN, subtask(parent_id=ids["beta task in mine"], title="a step", assignee="beta"))
    found = held(database, "alpha")
    assert "alpha project" not in found and "a step" not in found
    assert held(database, "beta")["a step"] == (Holding.ASSIGNEE,)


def test_a_task_under_the_owned_project_that_is_done_or_cancelled_is_left_out_and_a_row_is_listed_once(database: DeckDatabase) -> None:
    ids = tree(database)
    item_service.start_item(database, BETA, ids["beta task in mine"], "s")
    item_service.update_item(database, BETA, ids["beta task in mine"], dict(ACTUALS))
    item_service.move_state(database, BETA, ids["beta task in mine"], State.DONE, evidence="x https://example.test/proof")
    item_service.move_state(database, ALPHA.with_operator_said("drop it"), ids["alpha task in mine"], State.CANCELLED, reason="no")
    rows = read_service.list_mine(database, "alpha")
    assert [item.title for item, _ in rows] == ["alpha task in theirs"]
    assert len({item.id for item, _ in rows}) == len(rows)


def test_the_rows_come_in_the_one_order_of_what_to_do_whichever_way_they_are_held(database: DeckDatabase) -> None:
    ids = tree(database)
    item_service.update_item(database, HUMAN, ids["alpha task in theirs"], {"due": "2026-12-01"})
    item_service.update_item(database, HUMAN, ids["beta task in mine"], {"due": "2026-12-02"})
    mine = [item.title for item, _ in read_service.list_mine(database, "alpha")]
    in_the_one_order = [item.title for item in read_service.ordered_items(database) if item.title in mine]
    assert len(mine) == 3 and mine == in_the_one_order


def test_a_tier_that_owns_nothing_and_holds_nothing_has_no_rows_and_the_old_list_is_still_the_assigned_ones(database: DeckDatabase) -> None:
    tree(database)
    assert read_service.list_mine(database, "nobody") == []
    assert [item.title for item in read_service.list_assigned(database, "alpha")] == ["alpha task in mine", "alpha task in theirs"]
