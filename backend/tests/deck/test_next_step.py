"""The next step of a task (`next_step`): the one sentence that says what is done next, written when the row is made and rewritten by
its owner, a tab or the operator, and read back in the row view and the words the guard judges."""
from __future__ import annotations

from backend.deck.doors.row_view import row_json
from backend.deck.item import EDITABLE_FIELDS, FIELD_NAMES
from backend.deck.rules.judged_text import judged_text
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.tests.deck.builders import HUMAN, build_tree, task, tab

ALPHA = tab("alpha", "tab-alpha")
STEP = "Narrow the filter to three terms"


def test_the_next_step_is_a_field_anyone_who_may_edit_a_row_may_write() -> None:
    assert "next_step" in FIELD_NAMES and "next_step" in EDITABLE_FIELDS


def test_a_task_is_made_with_a_next_step_and_it_is_rewritten_as_the_work_moves(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], next_step=STEP))
    assert read_service.get_item(database, made.id).next_step == STEP
    item_service.update_item(database, ALPHA, made.id, {"next_step": "Try it on real data"})
    item_service.update_item(database, HUMAN, made.id, {"next_step": "Ship it"})
    assert read_service.get_item(database, made.id).next_step == "Ship it"
    assert read_service.get_item(database, ids["task"]).next_step is None


def test_the_row_view_and_the_judged_words_carry_the_next_step(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], next_step=STEP))
    assert row_json("personal", read_service.get_item(database, made.id))["next_step"] == STEP
    assert STEP in judged_text({"title": "t", "next_step": STEP})
