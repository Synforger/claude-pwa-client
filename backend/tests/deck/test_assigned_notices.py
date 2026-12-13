"""Telling a tier that it was given a row: made with its tier as the assignee, or changed to it; not the operator, not the writer's
own tier, not a change that leaves the assignee as it was."""
from __future__ import annotations

from backend.deck.notice import Notice
from backend.deck.rules.notices import assigned_notice
from backend.deck.service import item_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, NoticeKind
from backend.tests.deck.builders import HUMAN, build_tree, task, tab

ALPHA = tab("alpha")
BETA = tab("beta")


def given(row_id: int, to: str, title: str = "task") -> Notice:
    return Notice(NoticeKind.ASSIGNED, to, row_id, title)


def test_a_row_given_to_another_tier_names_that_tier_and_nothing_else_does() -> None:
    row = task(id=7, assignee="beta")
    assert assigned_notice(None, row, ALPHA) == given(7, "beta")
    assert assigned_notice(task(id=7, assignee="gamma"), row, ALPHA) == given(7, "beta")
    assert assigned_notice(task(id=7, assignee=None), row, HUMAN) == given(7, "beta")
    assert assigned_notice(None, row, HUMAN) == given(7, "beta")


def test_no_notice_for_the_operator_nobody_the_writers_own_tier_or_an_unchanged_assignee() -> None:
    assert assigned_notice(None, task(id=7, assignee=OPERATOR), ALPHA) is None
    assert assigned_notice(None, task(id=7, assignee=None), ALPHA) is None
    assert assigned_notice(None, task(id=7, assignee="  "), ALPHA) is None
    assert assigned_notice(None, task(id=7, assignee="alpha"), ALPHA) is None
    assert assigned_notice(task(id=7, assignee="beta"), task(id=7, assignee="alpha"), ALPHA) is None
    assert assigned_notice(task(id=7, assignee="beta"), task(id=7, assignee="beta", title="renamed"), ALPHA) is None


def test_a_made_row_tells_the_tier_it_was_given_to(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = item_service.make_item(database, ALPHA, task(parent_id=ids["project"], assignee="beta"))
    assert made.created and made.notices == (given(made.item.id, "beta"),)
    assert item_service.make_item(database, ALPHA, task(parent_id=ids["project"], assignee="alpha")).notices == ()
    assert item_service.make_item(database, ALPHA, task(parent_id=ids["project"], assignee=OPERATOR, ),).notices == ()
    assert item_service.create_item(database, ALPHA, task(parent_id=ids["project"], assignee="beta")).assignee == "beta"


def test_a_row_given_to_another_tier_by_a_change_tells_it_once(database: DeckDatabase) -> None:
    ids = build_tree(database)
    moved = item_service.update_item(database, ALPHA, ids["task"], {"assignee": "beta"})
    assert moved.notices == (given(ids["task"], "beta"),)
    assert item_service.update_item(database, ALPHA, ids["task"], {"assignee": "beta"}).notices == ()
    assert item_service.update_item(database, ALPHA, ids["task"], {"next_step": "renamed"}).notices == ()
    assert item_service.update_item(database, BETA.with_operator_said("rename it"), ids["task"], {"assignee": "beta", "title": "again"}).notices == ()
    back = item_service.update_item(database, BETA, ids["task"], {"assignee": "alpha"})
    assert back.notices == (given(ids["task"], "alpha", "again"),)
    to_operator = item_service.update_item(database, ALPHA, ids["task"], {"assignee": OPERATOR})
    assert to_operator.notices == ()


def test_a_row_of_an_outside_list_tells_the_tier_when_it_is_made_and_when_the_assignee_is_mended(database: DeckDatabase) -> None:
    ids = build_tree(database)
    fields = dict(level="task", parent_id=ids["project"], title="from outside", assignee="beta", done_condition="x")
    made = item_service.upsert_by_source(database, ALPHA, "list", "1", fields)
    assert made.created and made.notices == (given(made.item.id, "beta", "from outside"),)
    assert item_service.upsert_by_source(database, ALPHA, "list", "1", {**fields, "title": "renamed"}).notices == ()
    changed = item_service.upsert_by_source(database, ALPHA, "list", "1", {**fields, "assignee": "gamma"})
    assert changed.notices == (given(made.item.id, "gamma", "from outside"),)
