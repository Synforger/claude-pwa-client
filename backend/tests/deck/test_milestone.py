"""The milestone: a day by which something is to be done, that projects and lower milestones are tied to by a line (a project to any number of milestones, a
milestone with any number of projects). It is a row of its own level with the fields it is confirmed with (its owner tier, its day, what makes it done), it may sit under a theme,
the line is a link of the kind `milestone` from a project or a milestone to a milestone, and only the operator closes it. A file that holds them has taken step 15."""
from __future__ import annotations

import pytest

from backend.cli.deck_plan import BadWords, plan_of
from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.rules.confirm_rules import confirm_problems
from backend.deck.service import follow_service, item_service, link_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.vocabulary import Level, LinkKind, State
from backend.tests.deck.builders import HUMAN, build_tree, milestone, project, tab, task

ALPHA = tab("alpha", "tab-alpha")
BETA = tab("beta", "tab-beta")


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def made(database: DeckDatabase, **changes) -> int:
    return item_service.create_item(database, HUMAN, milestone(**changes)).id or 0


def test_step_15_is_the_milestone_and_a_file_takes_it(database: DeckDatabase) -> None:
    assert (MIGRATIONS[14].version, MIGRATIONS[14].name) == (15, "milestone")
    with database.reading() as connection:
        assert connection.execute("SELECT 1 FROM schema_version WHERE version = 15").fetchone() is not None
        assert connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = 'links_by_kind'").fetchone() is not None


def test_a_milestone_is_a_row_with_no_parent_that_holds_its_day_its_condition_and_its_tier(database: DeckDatabase) -> None:
    found = read_service.get_item(database, made(database))
    assert (found.level, found.parent_id, found.owner, found.due, found.done_condition, found.state) == (
        Level.MILESTONE, None, "alpha", "2026-12-28", "the event is held", State.TODO)


def test_a_milestone_confirmed_without_its_owner_its_day_or_its_condition_is_refused_for_each(database: DeckDatabase) -> None:
    assert sorted(codes(lambda: item_service.create_item(database, HUMAN, milestone(owner=None, due=None, done_condition=None)))) == [
        "missing_field:done_condition", "missing_field:due", "missing_field:owner"]
    # a provisional one (a tab puts it forward) is asked for them too when it is put forward, by the rule that confirming would ask
    assert sorted(confirm_problems(milestone(owner=None, due=None, state=State.PROVISIONAL), None)) == ["missing_field:due", "missing_field:owner"]
    assert confirm_problems(milestone(state=State.PROVISIONAL), None) == []


def test_a_milestone_sits_under_a_theme_or_nothing_and_holds_no_estimate(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert item_service.create_item(database, HUMAN, milestone(parent_id=ids["goal"])).parent_id == ids["goal"]
    assert codes(lambda: item_service.create_item(database, HUMAN, milestone(parent_id=ids["project"]))) == ["parent_must_be:goal"]
    assert codes(lambda: item_service.create_item(database, HUMAN, milestone(estimate_hours=2.0))) == ["milestone_has_no_estimate"]


def test_a_project_is_tied_to_several_milestones_and_a_milestone_has_several_projects(database: DeckDatabase) -> None:
    ids = build_tree(database)
    other_project = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], title="other")).id
    first, second = made(database), made(database, title="second", due="2027-01-20")
    for project_id, milestone_id in ((ids["project"], first), (other_project, first), (ids["project"], second)):
        link_service.add_link(database, ALPHA, project_id, LinkKind.MILESTONE, milestone_id)
    ties = sorted((link.item_id, link.other_id) for link in read_service.links_of(database, first) + read_service.links_of(database, second) if link.kind is LinkKind.MILESTONE)
    assert ties == sorted({(ids["project"], first), (other_project, first), (ids["project"], second)})
    # tied again: the line that is there, no second one
    again = link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, first)
    assert len([link for link in read_service.links_of(database, first) if link.kind is LinkKind.MILESTONE]) == 2 and again.other_id == first


def test_a_milestone_line_joins_a_project_or_a_milestone_to_a_milestone_and_nothing_else(database: DeckDatabase) -> None:
    ids = build_tree(database)
    event = made(database)
    refused = "milestone_line_project_or_milestone_to_milestone"
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["task"], LinkKind.MILESTONE, event)) == [refused]
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, ids["goal"])) == [refused]
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["goal"], LinkKind.MILESTONE, event)) == [refused]
    assert codes(lambda: link_service.add_link(database, ALPHA, event, LinkKind.MILESTONE, ids["project"])) == [refused]
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, external_db="other")) == ["external_only_depends_of_task_subtask_or_project"]
    assert codes(lambda: link_service.add_link(database, ALPHA, event, LinkKind.DEPENDS, made(database, title="again"))) == ["depends_only_task_subtask_or_project"]


def test_a_line_to_a_milestone_is_cut_like_any_line(database: DeckDatabase) -> None:
    ids = build_tree(database)
    event = made(database)
    line = link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, event)
    assert link_service.remove_link(database, ALPHA, line.id) == ()
    assert [link for link in read_service.links_of(database, event) if link.kind is LinkKind.MILESTONE] == []


def test_a_tab_makes_a_milestone_as_a_proposal_or_on_the_operators_words_and_not_by_itself(database: DeckDatabase) -> None:
    assert codes(lambda: item_service.create_item(database, ALPHA, milestone())) == ["needs_approval:make_milestone"]
    put_forward = item_service.create_item(database, ALPHA, milestone(state=State.PROVISIONAL))
    assert put_forward.state is State.PROVISIONAL and put_forward.id is not None


def test_only_the_operator_closes_a_milestone_and_not_even_its_owner_tier(database: DeckDatabase) -> None:
    event = made(database)
    for writer in (ALPHA, BETA):
        assert codes(lambda: item_service.move_state(database, writer, event, State.DONE)) == ["operator_only:milestone"]
        assert codes(lambda: item_service.move_state(database, writer, event, State.CANCELLED, reason="r")) == ["operator_only:milestone"]
    assert item_service.move_state(database, HUMAN, event, State.DONE).item.state is State.DONE
    other = made(database, title="by the operator")
    assert item_service.move_state(database, HUMAN, other, State.CANCELLED, reason="not held").item.state is State.CANCELLED


def test_a_tab_still_takes_up_and_cancels_a_provisional_milestone_it_put_forward(database: DeckDatabase) -> None:
    put_forward = item_service.create_item(database, ALPHA, milestone(state=State.PROVISIONAL)).id or 0
    assert item_service.move_state(database, ALPHA, put_forward, State.CANCELLED, reason="withdrawn").item.state is State.CANCELLED
    doing = made(database, title="doing")
    assert item_service.move_state(database, ALPHA, doing, State.DOING).item.state is State.DOING


def test_the_follow_pass_tells_the_owner_of_a_milestone_that_no_longer_fits(database: DeckDatabase) -> None:
    event = made(database)
    with database.transaction() as connection:
        from backend.deck.store import item_rows
        item_rows.replace(connection, item_rows.get(connection, event).with_changes(done_condition=None))
    off = follow_service.rows_off_the_rules(database)
    assert [(found.item.id, found.codes, found.to) for found in off] == [(event, ("missing_field:done_condition",), "alpha")]
    assert follow_service.holder_of(Item(level=Level.MILESTONE, owner="alpha")) == "alpha"


def test_milestone_add_makes_the_words_of_add_with_the_level_fixed_and_link_takes_the_new_kind() -> None:
    plan = plan_of("milestone", ["add", "Release", "--due", "2026-12-28", "--done-condition", "shipped", "--owner", "me"], "tab-alpha", None)
    assert (plan.method, plan.path) == ("POST", "/deck/items")
    assert plan.body["fields"] == {"level": "milestone", "title": "Release", "due": "2026-12-28", "done_condition": "shipped", "owner": "me"}
    listing = plan_of("milestone", ["--state", "all"], "tab-alpha", None)
    assert listing.method == "GET" and "level=milestone" in listing.path and "state=all" in listing.path
    tie = plan_of("link", ["5", "milestone", "9"], "tab-alpha", None)
    assert tie.body["kind"] == "milestone" and (tie.body["item_id"], tie.body["other_id"]) == (5, 9)
    with pytest.raises(BadWords):
        plan_of("link", ["5", "milestone"], "tab-alpha", None)


def test_link_takes_a_milestone_under_a_milestone_and_a_row_under_a_theme_and_says_the_new_words_in_its_usage() -> None:
    nest = plan_of("link", ["5", "milestone", "9"], "tab-alpha", None)
    assert nest.body["kind"] == "milestone"
    theme = plan_of("link", ["5", "theme", "2"], "tab-alpha", None)
    assert (theme.method, theme.path) == ("POST", "/deck/links") and theme.body["kind"] == "theme" and (theme.body["item_id"], theme.body["other_id"]) == (5, 2)
    with pytest.raises(BadWords) as bad:
        plan_of("link", ["5", "under", "2"], "tab-alpha", None)
    assert "theme" in str(bad.value) and "milestone" in str(bad.value)
