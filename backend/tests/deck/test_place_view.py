"""The two lists a row of the list carries: the themes it sits under and the milestones it works toward directly."""
from __future__ import annotations

from backend.deck.doors import book_reader
from backend.deck.service import item_service, link_service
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
    free = item_service.create_item(database, HUMAN, project(parent_id=None, title="free")).id or 0
    row = next(found for found in book_reader.read_rows(database, "personal") if found["id"] == free)
    assert (row["theme_ids"], row["milestone_ids"]) == ([], [])
