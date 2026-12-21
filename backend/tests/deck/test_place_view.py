"""The two lists a row of the list carries: the themes it sits under and the milestones it works toward directly."""
from __future__ import annotations

import pytest

from backend.deck.doors import book_reader
from backend.deck.refused import Refused
from backend.deck.service import item_service, link_service
from backend.deck.service.item_insert import insert_with_record
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import LinkKind
from backend.tests.deck.builders import HUMAN, build_tree, goal, milestone, project, tab

ALPHA = tab("alpha", "tab-alpha")


def test_the_rows_carry_their_themes_and_their_milestones_in_the_order_they_were_tied(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second = item_service.create_item(database, HUMAN, goal(title="second")).id or 0
    first_day = item_service.create_item(database, HUMAN, milestone(title="first", due="2026-12-20")).id or 0
    second_day = item_service.create_item(database, HUMAN, milestone(title="second", due="2026-12-28")).id or 0
    link_service.add_link(database, ALPHA, ids["project"], LinkKind.THEME, second)
    link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, second_day)
    link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, first_day)
    link_service.add_link(database, ALPHA, first_day, LinkKind.MILESTONE, second_day)
    rows = {row["id"]: row for row in book_reader.read_rows(database, "personal")}
    assert (rows[ids["project"]]["theme_ids"], rows[ids["project"]]["milestone_ids"]) == ([ids["goal"], second], [second_day, first_day])
    assert (rows[first_day]["theme_ids"], rows[first_day]["milestone_ids"]) == ([], [second_day])
    assert (rows[ids["task"]]["theme_ids"], rows[ids["task"]]["milestone_ids"]) == ([], [])
    assert (rows[ids["goal"]]["theme_ids"], rows[ids["goal"]]["milestone_ids"], rows[second]["theme_counts"]) == ([], [], {"open": 2, "late": 0})
    assert rows[ids["goal"]]["theme_counts"] == {"open": 2, "late": 0} and rows[ids["project"]]["theme_counts"] is None


def test_a_project_with_no_theme_has_an_empty_list(database: DeckDatabase) -> None:
    # A project with no parent is an old row: the rules refuse a new one, so it is put into the book as an older version made it.
    with database.transaction() as connection:
        free = insert_with_record(connection, database.stamp(None), HUMAN, project(parent_id=None, title="free")).id or 0
    row = next(found for found in book_reader.read_rows(database, "personal") if found["id"] == free)
    assert (row["theme_ids"], row["milestone_ids"]) == ([], [])


def test_a_project_under_a_milestone_works_toward_it_first_and_then_toward_the_lines(database: DeckDatabase) -> None:
    first = item_service.create_item(database, HUMAN, milestone(title="first", parent_id=None)).id or 0
    second = item_service.create_item(database, HUMAN, milestone(title="second", parent_id=None)).id or 0
    held = item_service.create_item(database, HUMAN, project(parent_id=first, title="held")).id or 0
    link_service.add_link(database, HUMAN, held, LinkKind.MILESTONE, second)
    rows = {found["id"]: found for found in book_reader.read_rows(database, "personal")}
    assert (rows[held]["theme_ids"], rows[held]["milestone_ids"]) == ([], [first, second])
    with pytest.raises(Refused) as caught:
        link_service.add_link(database, HUMAN, held, LinkKind.MILESTONE, first)
    assert caught.value.codes == ["milestone_already_parent"]
