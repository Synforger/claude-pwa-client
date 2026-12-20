"""The day a row was done (`done_at`): the time of the line of its record that moved it into done, not the time of its last change;
left empty for a row that is not done, and a row done again carries its new time."""
from __future__ import annotations

from backend.deck.doors import book_reader
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import State
from backend.tests.deck.builders import HUMAN, build_tree, tab

ALPHA = tab("alpha", "tab-alpha")


def done_at_of(database: DeckDatabase, item_id: int) -> str | None:
    return next(row for row in book_reader.read_rows(database, "personal") if row["id"] == item_id)["done_at"]


def finish(database: DeckDatabase, item_id: int) -> None:
    item_service.move_state(database, ALPHA, item_id, State.DOING)
    item_service.record_actual(database, ALPHA, item_id, head_pct=1.0, children_pct=2.0, hours=3.0)
    item_service.move_state(database, ALPHA, item_id, State.DONE, evidence="merged https://example.test/proof")


def test_a_row_that_is_not_done_has_no_done_at(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert done_at_of(database, ids["task"]) is None
    item_service.move_state(database, ALPHA, ids["task"], State.DOING)
    assert done_at_of(database, ids["task"]) is None


def test_a_done_row_carries_the_time_of_the_line_that_moved_it_into_done(database: DeckDatabase) -> None:
    ids = build_tree(database)
    finish(database, ids["task"])
    moved = [event for event in read_service.events_of(database, ids["task"]) if event.payload.get("to") == "done"]
    assert len(moved) == 1 and done_at_of(database, ids["task"]) == moved[0].at


def test_a_change_after_done_moves_updated_at_but_not_done_at(database: DeckDatabase) -> None:
    ids = build_tree(database)
    finish(database, ids["task"])
    before = done_at_of(database, ids["task"])
    item_service.update_item(database, HUMAN, ids["task"], {"title": "renamed after it was done"})
    row = next(row for row in book_reader.read_rows(database, "personal") if row["id"] == ids["task"])
    assert row["updated_at"] > before and row["done_at"] == before


def test_a_row_taken_up_again_has_none_and_done_again_has_the_new_time(database: DeckDatabase) -> None:
    ids = build_tree(database)
    finish(database, ids["task"])
    first = done_at_of(database, ids["task"])
    item_service.move_state(database, ALPHA, ids["task"], State.DOING)
    assert done_at_of(database, ids["task"]) is None
    item_service.record_actual(database, ALPHA, ids["task"], head_pct=1.0, children_pct=2.0, hours=3.0)
    item_service.move_state(database, ALPHA, ids["task"], State.DONE, evidence="merged again https://example.test/proof")
    assert done_at_of(database, ids["task"]) > first
