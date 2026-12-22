"""The themes a row sits under: the first by `parent_id`, the later ones by lines of the kind `theme`. A theme, a project and a milestone sit under any number of themes; a
task takes its theme as its parent and no line; a theme never ends up under itself."""
from __future__ import annotations

import pytest

from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.rules.theme_links import theme_ids_of
from backend.deck.service import item_service, link_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import Level, LinkKind, State
from backend.tests.deck.builders import HUMAN, build_tree, goal, milestone, project, tab, task

ALPHA = tab("alpha", "tab-alpha")
THEME = LinkKind.THEME


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def theme(database: DeckDatabase, title: str, **changes) -> int:
    return item_service.create_item(database, HUMAN, goal(title=title, **changes)).id or 0


def test_a_project_sits_under_several_themes_by_its_parent_and_by_lines(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second, third = theme(database, "second"), theme(database, "third")
    link_service.add_link(database, ALPHA, ids["project"], THEME, second)
    link_service.add_link(database, ALPHA, ids["project"], THEME, third)
    rows = {row.id: row for row in read_service.list_items(database)}
    links = read_service.list_links(database)
    assert theme_ids_of(rows[ids["project"]], rows, links) == [ids["goal"], second, third]
    again = link_service.add_link(database, ALPHA, ids["project"], THEME, second)
    assert len([link for link in read_service.list_links(database) if link.kind is THEME]) == 2 and again.other_id == second


def test_a_milestone_and_a_theme_sit_under_several_themes_too(database: DeckDatabase) -> None:
    ids = build_tree(database)
    other = theme(database, "other")
    under = item_service.create_item(database, HUMAN, goal(title="under", parent_id=ids["goal"])).id or 0
    event = item_service.create_item(database, HUMAN, milestone(parent_id=ids["goal"])).id or 0
    link_service.add_link(database, ALPHA, under, THEME, other)
    link_service.add_link(database, ALPHA, event, THEME, other)
    rows = {row.id: row for row in read_service.list_items(database)}
    links = read_service.list_links(database)
    assert theme_ids_of(rows[under], rows, links) == [ids["goal"], other]
    assert theme_ids_of(rows[event], rows, links) == [ids["goal"], other]


def test_a_task_takes_no_theme_line_and_its_theme_is_its_parent(database: DeckDatabase) -> None:
    ids = build_tree(database)
    other = theme(database, "other")
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["task"], THEME, other)) == ["theme_link_not_for_task"]
    request = item_service.create_item(database, ALPHA, Item(level=Level.SUBTASK, parent_id=ids["task"], title="request", assignee="alpha",
                                                           done_condition="one line", start_planned="2026-12-01", due="2026-12-10")).id or 0
    assert codes(lambda: link_service.add_link(database, ALPHA, request, THEME, other)) == ["theme_link_not_for_task"]
    upkeep = item_service.create_item(database, ALPHA, task(parent_id=ids["goal"], title="upkeep")).id or 0
    rows = {row.id: row for row in read_service.list_items(database)}
    assert theme_ids_of(rows[upkeep], rows, []) == [ids["goal"]] and theme_ids_of(rows[ids["task"]], rows, []) == []
    assert theme_ids_of(rows[request], rows, []) == []


def test_a_theme_line_goes_to_a_theme_only_and_not_twice_to_the_parent(database: DeckDatabase) -> None:
    ids = build_tree(database)
    event = item_service.create_item(database, HUMAN, milestone()).id or 0
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["project"], THEME, event)) == ["theme_link_to_theme_only"]
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["project"], THEME, ids["goal"])) == ["theme_already_parent"]
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["project"], THEME, ids["project"])) == ["link_to_itself"]


def test_a_theme_never_ends_up_under_itself_by_a_line_or_by_a_parent(database: DeckDatabase) -> None:
    top = theme(database, "top")
    middle = item_service.create_item(database, HUMAN, goal(title="middle", parent_id=top)).id or 0
    bottom = theme(database, "bottom")
    link_service.add_link(database, ALPHA, bottom, THEME, middle)
    assert codes(lambda: link_service.add_link(database, ALPHA, top, THEME, bottom)) == ["theme_cycle"]
    assert codes(lambda: link_service.add_link(database, ALPHA, middle, THEME, bottom)) == ["theme_cycle"]
    with database.transaction() as connection:
        with pytest.raises(Refused) as moved:
            item_service.reparent_within(connection, database.stamp(), HUMAN, top, bottom)
    assert moved.value.codes == ["theme_cycle"]


def test_a_project_under_no_theme_or_milestone_is_refused_and_a_theme_under_a_theme_is_made(database: DeckDatabase) -> None:
    assert codes(lambda: item_service.create_item(database, HUMAN, project(parent_id=None, title="free"))) == ["missing_field:parent"]
    top = theme(database, "top")
    free = item_service.create_item(database, HUMAN, project(parent_id=top, title="free")).id or 0
    child = item_service.create_item(database, HUMAN, goal(title="child", parent_id=top)).id or 0
    assert read_service.get_item(database, child).parent_id == top
    assert codes(lambda: item_service.create_item(database, HUMAN, goal(title="bad", parent_id=free))) == ["parent_must_be:goal"]


def test_a_task_is_made_under_a_project_or_a_theme_and_under_nothing_else(database: DeckDatabase) -> None:
    ids = build_tree(database)
    under_theme = item_service.create_item(database, ALPHA, task(parent_id=ids["goal"], title="upkeep")).id or 0
    assert read_service.get_item(database, under_theme).parent_id == ids["goal"]
    assert codes(lambda: item_service.create_item(database, ALPHA, task(parent_id=ids["task"], title="under a task"))) == ["parent_must_be:project_or_goal_or_milestone"]
    assert codes(lambda: item_service.create_item(database, ALPHA, task(parent_id=None, title="no parent"))) == ["missing_field:parent"]


def test_a_theme_is_moved_by_the_operator_only(database: DeckDatabase) -> None:
    top = theme(database, "top")
    assert codes(lambda: item_service.move_state(database, ALPHA, top, State.DOING)) == ["operator_only:goal"]
    assert codes(lambda: item_service.move_state(database, ALPHA, top, State.DONE)) == ["operator_only:goal"]
    assert codes(lambda: item_service.move_state(database, ALPHA, top, State.CANCELLED, reason="r")) == ["operator_only:goal"]
    assert item_service.move_state(database, HUMAN, top, State.DONE).item.state is State.DONE
