"""The questions that wait for the operator come in the one order of what to do: a question held back by a dependency is last, one
whose deadline is within three days is first, then the hand order, then the due day; books are put together by the place each
row has in its own book, a tie by the nearer day and then by the name of the book."""
from __future__ import annotations

from backend.deck.doors.your_turn import read_your_turn
from backend.deck.sample.ticking_clock import TickingClock
from backend.deck.service import item_service, link_service
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
from backend.deck.vocabulary import LinkKind, State
from backend.tests.deck.builders import ESTIMATES, HUMAN, build_tree, operator_subtask, tab, task

ALPHA = tab("alpha", "tab-alpha")


def ask(database: DeckDatabase, parent: int, title: str, due: str, **more) -> int:
    return item_service.create_item(database, ALPHA, operator_subtask(parent_id=parent, title=title, due=due, **more)).id


def another_task(database: DeckDatabase, ids: dict) -> int:
    return item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="other", **ESTIMATES)).id


def titles(*books: tuple[str, DeckDatabase]) -> list[str]:
    return [f"{entry['item']['book']}:{entry['item']['title']}" for entry in read_your_turn(list(books))["open"]]


def test_the_questions_come_blocked_last_near_deadline_first_then_by_the_hand_order_and_then_by_due(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second, third = another_task(database, ids), another_task(database, ids)
    blocked = ask(database, ids["task"], "blocked", "2026-12-01")
    ask(database, ids["task"], "first in hand", "2026-12-20")
    ask(database, ids["task"], "second in hand", "2026-12-15")
    ask(database, second, "later task, nearer due", "2026-12-02")
    ask(database, second, "urgent", "2026-12-03", deadline="2026-12-03")
    link_service.add_link(database, ALPHA, blocked, LinkKind.DEPENDS, third)
    assert titles(("personal", database)) == [
        "personal:urgent", "personal:first in hand", "personal:second in hand", "personal:later task, nearer due", "personal:blocked"]


def test_the_count_and_the_answered_and_provisional_rows_are_not_changed_by_the_order(database: DeckDatabase) -> None:
    ids = build_tree(database)
    answered = ask(database, ids["task"], "answered", "2026-12-05")
    ask(database, ids["task"], "waiting", "2026-12-06")
    item_service.answer_item(database, HUMAN, answered, "yes")
    maybe = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="maybe", state=State.PROVISIONAL)).id
    turn = read_your_turn([("personal", database)])
    assert [entry["item"]["title"] for entry in turn["open"]] == ["waiting"] and turn["count"] == 1
    assert [entry["item"]["id"] for entry in turn["answered"]] == [answered]
    assert [entry["item"]["id"] for entry in turn["provisional"]] == [maybe]


def test_books_are_put_together_by_the_place_in_their_own_order_then_the_nearer_day_then_the_name_of_the_book() -> None:
    def book(due: str, **more) -> DeckDatabase:
        database = DeckDatabase.open(MEMORY_PATH, clock=TickingClock())
        ask(database, build_tree(database)["task"], "q", due, **more)
        return database

    opened = {"zeta": book("2026-12-10"), "alpha": book("2026-12-20"), "beta": book("2026-12-10"), "gamma": book("2026-12-30"),
              "urgent": book("2026-12-30", deadline="2026-12-03")}
    try:
        assert titles(*opened.items()) == ["urgent:q", "beta:q", "zeta:q", "alpha:q", "gamma:q"]
    finally:
        for database in opened.values():
            database.close()


def test_a_row_without_a_place_in_the_order_comes_after_the_rows_that_have_one(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"], title="someday", due=None, state=State.SOMEDAY))
    ask(database, ids["task"], "later", "2026-12-25")
    assert titles(("personal", database)) == ["personal:later", "personal:someday"]
