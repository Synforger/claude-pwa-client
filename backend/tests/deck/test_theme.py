"""The theme (level `goal`): a theme holds an overview (`overview`) and is made with no due day or deadline, `tabs deck add goal --overview` and `set --overview` write the
overview (`--summary` stays the proposal's heading). The steps of the tables run without a gap, the `views` table of step 22 stays (nothing reads it any more)."""
from __future__ import annotations

import pytest

from backend.cli.deck_plan import BadWords, plan_of
from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.service import item_insert, item_service, read_service
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.vocabulary import Level, State
from backend.tests.deck.builders import HUMAN, build_tree, goal, tab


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
    undated = item_service.create_item(database, HUMAN, Item(level=Level.GOAL, title="Theme", owner="operator", done_condition="what it aims at"))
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


def _codes(work) -> list[str]:
    with pytest.raises(Refused) as refused:
        work()
    return list(refused.value.codes)


def test_a_theme_made_with_no_owner_is_refused_whoever_makes_it_and_in_whatever_state(database) -> None:
    alpha = tab("alpha", "tab-alpha")
    assert _codes(lambda: item_service.create_item(database, alpha, goal(owner=None, state=State.PROVISIONAL))) == ["missing_field:owner"]
    assert _codes(lambda: item_service.create_item(database, HUMAN, goal(owner=None))) == ["missing_field:owner"]
    assert item_service.create_item(database, alpha, goal(owner="alpha", state=State.PROVISIONAL)).owner == "alpha"


def test_an_old_theme_with_no_owner_is_written_and_moved_but_a_provisional_one_is_confirmed_only_with_an_owner(database) -> None:
    # a theme with no owner is an old row: the rules refuse a new one, so it is put into the book as an older version made it
    with database.transaction() as connection:
        old = item_insert.insert_with_record(connection, database.stamp(None), HUMAN, goal(owner=None, title="old")).id or 0
        maybe = item_insert.insert_with_record(connection, database.stamp(None), HUMAN, goal(owner=None, title="maybe", state=State.PROVISIONAL)).id or 0
    item_service.update_item(database, HUMAN, old, {"title": "old, renamed", "overview": "still written"})
    assert item_service.move_state(database, HUMAN, old, State.DOING).item.state is State.DOING
    assert _codes(lambda: item_service.move_state(database, HUMAN, maybe, State.TODO)) == ["missing_field:owner"]
    item_service.update_item(database, HUMAN, maybe, {"owner": "operator"})
    assert item_service.move_state(database, HUMAN, maybe, State.TODO).item.state is State.TODO
