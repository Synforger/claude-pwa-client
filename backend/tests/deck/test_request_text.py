"""The first words of a request (`request_text`): written when a row is made, never changed after, by a human or a tab, and
kept when a row of an outside list is mended with the same words."""
from __future__ import annotations

import pytest

from backend.deck.refused import Refused
from backend.deck.rules.edit_rules import unknown_or_fixed_fields
from backend.deck.rules.judged_text import judged_text
from backend.deck.item import EDITABLE_FIELDS, FIELD_NAMES
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.doors.row_view import row_json
from backend.tests.deck.builders import HUMAN, build_tree, task, tab

ALPHA = tab("alpha", "tab-alpha")
SAID = "Make the list by project, and tell me when the week view is done."


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def test_the_request_is_a_field_of_a_row_that_no_update_may_name() -> None:
    assert "request_text" in FIELD_NAMES and "request_text" not in EDITABLE_FIELDS
    assert unknown_or_fixed_fields(["request_text", "title", "state"]) == ["request_text_fixed", "field_not_editable:state"]


def test_a_row_is_made_with_its_request_and_the_row_view_and_the_judged_words_carry_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], request_text=SAID))
    kept = read_service.get_item(database, made.id)
    assert kept.request_text == SAID
    assert row_json("personal", kept)["request_text"] == SAID
    assert SAID in judged_text({"title": "t", "request_text": SAID})
    assert read_service.get_item(database, ids["task"]).request_text is None


@pytest.mark.parametrize("writer", [ALPHA, HUMAN], ids=["tab", "human"])
def test_the_request_is_not_changed_after_by_a_tab_or_a_human_not_even_to_the_same_words_or_to_none(database: DeckDatabase, writer) -> None:
    ids = build_tree(database)
    made = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], request_text=SAID))
    before = read_service.events_of(database, made.id)
    for value in ("Something else", SAID, None, ""):
        assert codes(lambda: item_service.update_item(database, writer, made.id, {"request_text": value})) == ["request_text_fixed"]
    assert codes(lambda: item_service.update_item(database, writer, made.id, {"title": "new", "request_text": "x"})) == ["request_text_fixed"]
    kept = read_service.get_item(database, made.id)
    assert (kept.request_text, kept.title) == (SAID, "task") and read_service.events_of(database, made.id) == before


def test_a_row_made_without_a_request_cannot_be_given_one_later(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: item_service.update_item(database, HUMAN, ids["task"], {"request_text": SAID})) == ["request_text_fixed"]


def test_a_row_of_an_outside_list_is_mended_with_the_same_request_and_refused_with_another(database: DeckDatabase) -> None:
    ids = build_tree(database)
    fields = dict(level="task", parent_id=ids["project"], title="from outside", assignee="alpha", done_condition="x", request_text=SAID)
    first = item_service.upsert_by_source(database, ALPHA, "list", "1", fields)
    assert first.created and first.item.request_text == SAID
    again = item_service.upsert_by_source(database, ALPHA, "list", "1", {**fields, "title": "renamed"})
    assert not again.created and (again.item.title, again.item.request_text) == ("renamed", SAID)
    assert codes(lambda: item_service.upsert_by_source(database, ALPHA, "list", "1", {**fields, "request_text": "other"})) == [
        "request_text_fixed"]
    assert read_service.get_item(database, first.item.id).request_text == SAID
