"""The theme (level `goal`) and how a page is shown: a theme holds an overview (`overview`) and is made with no due day or deadline, `tabs deck add goal --overview` and
`set --overview` write the overview (`--summary` stays the proposal's heading), and the view of a page (kind, filters, sort, grouping, columns, how a
done row is shown) is read as the default until the operator saves one, and is refused for what it cannot hold. The doors are `GET` and `PUT /deck/operator/views/{page_key}`."""
from __future__ import annotations

import pytest

from backend.cli.deck_plan import BadWords, plan_of
from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.rules.view_rules import default_view, split_page_key
from backend.deck.service import item_service, read_service, view_service
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.view import ViewKind
from backend.deck.vocabulary import Level
from backend.tests.deck.builders import HUMAN, build_tree, goal
from backend.tests.deck.deck_env import deck_env, make_tree  # noqa: F401

BOOK_PAGE = "book:personal"


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def test_the_steps_of_the_tables_run_without_a_gap_and_the_theme_and_the_views_have_theirs() -> None:
    assert [step.version for step in MIGRATIONS][19:23] == [20, 21, 22, 23]
    assert [step.name for step in MIGRATIONS if step.version in (20, 22, 23)] == ["overview", "views", "view_levels"]


def test_a_theme_keeps_its_overview_and_the_overview_is_written_over(database) -> None:
    made = item_service.create_item(database, HUMAN, goal(overview="What there is under it and what it aims at"))
    assert read_service.get_item(database, made.id).overview == "What there is under it and what it aims at"
    item_service.update_item(database, HUMAN, made.id, {"overview": "Written over"})
    assert read_service.get_item(database, made.id).overview == "Written over"
    assert read_service.get_item(database, build_tree(database)["goal"]).overview is None


def test_a_theme_is_made_with_no_due_and_no_deadline_and_a_day_it_holds_is_kept(database) -> None:
    undated = item_service.create_item(database, HUMAN, Item(level=Level.GOAL, title="Theme", done_condition="what it aims at"))
    assert read_service.get_item(database, undated.id).due is None
    dated = item_service.create_item(database, HUMAN, goal())
    assert (read_service.get_item(database, dated.id).due, read_service.get_item(database, dated.id).deadline) == ("2026-12-28", "2026-12-31")


def test_overview_writes_the_overview_of_a_row_and_summary_stays_the_heading_of_a_proposal() -> None:
    added = plan_of("add", ["goal", "Theme", "--overview", "the overview", "--done-condition", "x"], "ses_a", "conv-1")
    assert added.body["fields"]["overview"] == "the overview"
    changed = plan_of("set", ["5", "--overview", "the overview"], "ses_a", "conv-1")
    assert changed.body["changes"] == {"overview": "the overview"}
    proposed = plan_of("add", ["goal", "Theme", "--proposal", "p", "--overview", "the overview", "--summary", "puts a theme forward", "--reason", "r", "--context", "c", "--done-condition", "x"],
                       "ses_a", "conv-1")
    assert proposed.body["summary"] == "puts a theme forward" and proposed.body["fields"]["overview"] == "the overview" and "summary" not in proposed.body["fields"]
    with pytest.raises(BadWords):
        plan_of("add", ["goal", "Theme", "--summary", "x"], "ses_a", "conv-1")


def test_a_page_key_names_its_book_and_its_row() -> None:
    assert split_page_key("book:personal") == ("personal", None)
    assert split_page_key("item:company:12") == ("company", 12)
    assert [split_page_key(key) for key in ("", "book:", "item:personal", "item:personal:x", "row:personal:1", "item::3")] == [None] * 6


def test_a_page_with_no_saved_view_shows_a_table_with_done_rows_left_out_and_requests_as_rows(database) -> None:
    view = view_service.saved_view(database, BOOK_PAGE)
    assert view is None
    shown = default_view(BOOK_PAGE)
    assert (shown.kind.value, shown.closed_mode.value, shown.show_requests, shown.show_provisional, shown.show_cancelled) == ("table", "hide", True, False, False)
    assert (shown.filters, shown.sort, shown.group, shown.hidden_columns) == ({}, (), None, ())


def test_a_saved_view_is_read_back_and_a_field_left_out_takes_its_default(database) -> None:
    view_service.save_view(database, BOOK_PAGE, {"kind": "kanban", "filters": {"agent": ["alpha", "beta"]}, "sort": [{"column": "due", "direction": "desc"}, {"column": "title"}],
                                                 "group": "project", "hidden_columns": ["progress"], "closed_mode": "bottom", "show_cancelled": True})
    saved = view_service.saved_view(database, BOOK_PAGE)
    assert (saved.kind.value, saved.filters, saved.group, saved.hidden_columns, saved.closed_mode.value) == ("kanban", {"agent": ("alpha", "beta")}, "project", ("progress",), "bottom")
    assert [(key.column, key.direction) for key in saved.sort] == [("due", "desc"), ("title", "asc")]
    assert (saved.show_requests, saved.show_provisional, saved.show_cancelled) == (True, False, True)
    view_service.save_view(database, BOOK_PAGE, {"kind": "gantt"})
    assert view_service.saved_view(database, BOOK_PAGE) == default_view(BOOK_PAGE).__class__(page_key=BOOK_PAGE, kind=ViewKind.GANTT)


@pytest.mark.parametrize("fields, wrong", [
    ({"kind": "board"}, "kind"), ({"closed_mode": "away"}, "closed_mode"), ({"sort": [{"column": "a"}, {"column": "b"}, {"column": "c"}]}, "sort"),
    ({"sort": [{"column": "a"}, {"column": "a", "direction": "desc"}]}, "sort"), ({"sort": [{"column": "a", "direction": "sideways"}]}, "sort"),
    ({"filters": {"agent": "alpha"}}, "filters"), ({"hidden_columns": [" "]}, "hidden_columns"), ({"show_requests": "yes"}, "show_requests"),
    ({"group": ""}, "group"), ({"colour": "red"}, "colour"), ({"open_levels": {"milestone": True}}, "open_levels"), ({"open_levels": {"goal": "yes"}}, "open_levels"),
    ({"open_levels": ["goal"]}, "open_levels"), ({"requests_as_cards": 1}, "requests_as_cards"),
])
def test_a_view_that_cannot_be_kept_is_refused_by_the_field_and_nothing_is_written(database, fields: dict, wrong: str) -> None:
    assert codes(lambda: view_service.save_view(database, BOOK_PAGE, {"kind": "tree", **fields})) == [f"invalid_view:{wrong}"]
    assert view_service.saved_view(database, BOOK_PAGE) is None


def test_the_screen_reads_the_default_saves_a_view_and_reads_it_back(deck_env) -> None:
    first = deck_env.screen.get(f"/deck/operator/views/{BOOK_PAGE}")
    assert first.status_code == 200 and first.json()["view"] == {
        "page_key": BOOK_PAGE, "kind": "table", "filters": {}, "sort": [], "group": None, "hidden_columns": [], "closed_mode": "hide", "show_requests": True,
        "show_provisional": False, "show_cancelled": False, "open_levels": {"goal": True, "project": True, "task": False}, "requests_as_cards": False, "saved": False}
    put = deck_env.screen.put(f"/deck/operator/views/{BOOK_PAGE}", json={"kind": "tree", "closed_mode": "flow", "sort": [{"column": "due"}], "group": None})
    assert put.status_code == 200 and put.json()["view"]["saved"] is True
    again = deck_env.screen.get(f"/deck/operator/views/{BOOK_PAGE}").json()["view"]
    assert (again["kind"], again["closed_mode"], again["sort"], again["saved"]) == ("tree", "flow", [{"column": "due", "direction": "asc"}], True)
    assert deck_env.screen.get("/deck/operator/views/book:company").json()["view"]["saved"] is False


def test_a_view_keeps_which_kinds_of_row_open_at_first_and_whether_requests_are_cards_and_a_kind_left_out_stays_as_it_opens(deck_env) -> None:
    put = deck_env.screen.put(f"/deck/operator/views/{BOOK_PAGE}", json={"kind": "gantt", "open_levels": {"task": True, "goal": False}, "requests_as_cards": True})
    assert put.status_code == 200
    view = deck_env.screen.get(f"/deck/operator/views/{BOOK_PAGE}").json()["view"]
    assert (view["open_levels"], view["requests_as_cards"]) == ({"goal": False, "project": True, "task": True}, True)


def test_the_page_of_a_row_is_kept_only_for_a_row_that_is_in_the_book(deck_env) -> None:
    ids = make_tree(deck_env)
    assert deck_env.screen.put(f"/deck/operator/views/item:personal:{ids['goal']}", json={"kind": "kanban"}).status_code == 200
    missing = deck_env.screen.put("/deck/operator/views/item:personal:9999", json={"kind": "kanban"})
    assert (missing.status_code, missing.json()["detail"]["code"]) == (404, "deck_not_found")


def test_a_bad_key_a_book_that_is_not_declared_and_a_field_that_cannot_be_kept_are_refused_and_the_tabs_side_is_shut(deck_env) -> None:
    bad_key = deck_env.screen.get("/deck/operator/views/page:personal")
    assert (bad_key.status_code, bad_key.json()["detail"]["params"]["codes"]) == (400, ["invalid_view:page_key"])
    unknown = deck_env.screen.get("/deck/operator/views/book:nowhere")
    assert (unknown.status_code, unknown.json()["detail"]["code"]) == (404, "deck_unknown_book")
    refused = deck_env.screen.put(f"/deck/operator/views/{BOOK_PAGE}", json={"sort": [{"column": "a"}, {"column": "b"}, {"column": "c"}]})
    assert (refused.status_code, refused.json()["detail"]["params"]["codes"]) == (400, ["invalid_view:sort"])
    assert deck_env.screen.put(f"/deck/operator/views/{BOOK_PAGE}", json={"kind": "board"}).status_code == 422
    assert deck_env.screen.get(f"/deck/operator/views/{BOOK_PAGE}").json()["view"]["saved"] is False
    assert deck_env.public.get(f"/deck/operator/views/{BOOK_PAGE}").status_code == 403
