"""`only` of the table of accounts by tier: what a row gives with it applied (`ResolvedAccounts`), an `only` that cannot be
used, what the settings may write of it, and the hierarchy write that sets or takes it off. Pure: no tab, no file.
"""
from __future__ import annotations

import copy

import pytest

from backend.accounts.tier_account_settings import (
    OnlyAccounts, ResolvedAccounts, TierAccounts, TierTable, parse_table, plan_hierarchy_write, problems, tier_mark)
from backend.settings.settings_fields import CHANGEABLE_PATHS, Rejected, apply_update

ACCOUNTS = {"personal": {}, "work": {}}
TIER = "tiers/C/tiers/S"
MARK = tier_mark(TIER)
ROW = {"label": "Company", "parent": "work", "child": "personal"}


def settings(**table: object) -> dict:
    return {"accounts": ACCOUNTS, "tier_accounts": {"default": {"parent": "personal", "child": "personal"}, **table}}


def table_of(**row_fields: object) -> TierTable:
    return parse_table(settings(tiers={MARK: {**ROW, **row_fields}}), "personal")


@pytest.mark.parametrize("only, expected", [
    ({}, ("work", "personal", None, OnlyAccounts())),
    ({"parent": "personal"}, ("personal", "personal", None, OnlyAccounts(parent="personal"))),
    ({"child": "work"}, ("work", "work", "work", OnlyAccounts(child="work"))),
    ({"parent": "personal", "child": "work"}, ("personal", "work", "work", OnlyAccounts("personal", "work"))),
])
def test_a_row_gives_its_only_in_place_of_its_values_and_keeps_the_values(only, expected):
    table = table_of(only=only)
    parent, child, forced, keep_on = expected
    assert table.for_tier(TIER) == ResolvedAccounts(parent, child, forced, keep_on, "Company")
    assert (table.rows[MARK].parent, table.rows[MARK].child) == ("work", "personal")     # taking `only` off restores them


def test_the_tiers_inside_a_row_and_the_default_are_resolved_the_same_way():
    table = parse_table(settings(default={"parent": "personal", "child": "personal", "only": {"child": "work"}},
                                 tiers={MARK: {**ROW, "only": {"parent": "personal"}}}), "personal")
    assert table.for_tier(f"{TIER}/tiers/Deeper").parent == "personal"
    assert table.for_tier("tiers/Else") == ResolvedAccounts("personal", "work", "work", OnlyAccounts(child="work"), None)
    assert [accounts.child for accounts in table.resolved_accounts()] == ["work", "personal"]       # default, then rows


def test_kept_account_is_the_only_of_the_side_the_tab_is_on():
    resolved = table_of(only={"parent": "personal", "child": "work"}).for_tier(TIER)
    assert (resolved.kept_account(is_child=False), resolved.kept_account(is_child=True)) == ("personal", "work")
    assert table_of().for_tier(TIER).kept_account(is_child=True) is None


@pytest.mark.parametrize("only", ["work", ["work"], {"parent": "default"}, {"child": "none"}, {"parent": "gone"},
                                  {"colour": "work"}, {"parent": 3}])
def test_an_only_that_cannot_be_used_is_left_out_alone_and_the_row_stays(only):
    values = settings(tiers={MARK: {**ROW, "only": only}})
    table = parse_table(values, "personal")
    assert table.rows[MARK].only == OnlyAccounts()
    assert table.for_tier(TIER).parent == "work"                               # the row's own value, not the default
    [found] = problems(values)
    assert found.startswith(f"tier_accounts.tiers.{MARK}: `only") and TIER not in found


def test_an_only_of_the_default_that_cannot_be_used_is_left_out_and_said():
    values = settings(default={"parent": "personal", "child": "personal", "only": {"child": "default"}})
    assert parse_table(values, "personal").default.only == OnlyAccounts()
    assert problems(values)[0].startswith("tier_accounts.default: `only.child`")


def test_an_empty_only_is_no_only_and_no_problem():
    values = settings(tiers={MARK: {**ROW, "only": {}}})
    assert problems(values) == [] and parse_table(values, "personal").rows[MARK].only == OnlyAccounts()


def test_a_table_without_only_gives_what_it_gave_before():
    plain = parse_table(settings(tiers={MARK: ROW}), "personal")
    assert plain.for_tier(TIER) == ResolvedAccounts("work", "personal", None, OnlyAccounts(), "Company")


@pytest.mark.parametrize("path", [
    "tier_accounts.default.only.parent", "tier_accounts.default.only.child",
    "tier_accounts.tiers.<mark>.only.parent", "tier_accounts.tiers.<mark>.only.child"])
def test_the_settings_say_they_may_change_only(path):
    assert path in CHANGEABLE_PATHS


def _write(current: dict, update: dict) -> dict:
    return apply_update(copy.deepcopy(current), update)[0]


def test_the_settings_write_and_take_off_each_side_of_only():
    current = settings(tiers={MARK: ROW})
    both = _write(current, {"tier_accounts": {"tiers": {MARK: {"only": {"parent": "personal", "child": "work"}}}}})
    assert both["tier_accounts"]["tiers"][MARK]["only"] == {"parent": "personal", "child": "work"}
    one = _write(both, {"tier_accounts": {"tiers": {MARK: {"only": {"parent": None}}}}})
    assert one["tier_accounts"]["tiers"][MARK]["only"] == {"child": "work"}
    none = _write(one, {"tier_accounts": {"tiers": {MARK: {"only": {"child": None}}}}})
    assert "only" not in none["tier_accounts"]["tiers"][MARK]                      # the last side takes the key with it
    gone = _write(both, {"tier_accounts": {"tiers": {MARK: {"only": None}}}})
    assert "only" not in gone["tier_accounts"]["tiers"][MARK]
    on_default = _write(current, {"tier_accounts": {"default": {"only": {"child": "work"}}}})
    assert on_default["tier_accounts"]["default"]["only"] == {"child": "work"}


@pytest.mark.parametrize("update", [
    {"tier_accounts": {"tiers": {MARK: {"only": {"parent": "default"}}}}},
    {"tier_accounts": {"tiers": {MARK: {"only": {"child": "none"}}}}},
    {"tier_accounts": {"tiers": {MARK: {"only": {"child": "gone"}}}}},
    {"tier_accounts": {"tiers": {MARK: {"only": "work"}}}},
    {"tier_accounts": {"tiers": {MARK: {"only": {"colour": "work"}}}}},
])
def test_the_settings_refuse_an_only_the_client_would_not_use(update):
    with pytest.raises(Rejected) as refused:
        _write(settings(tiers={MARK: ROW}), update)
    assert TIER not in " ".join(refused.value.reasons)


def test_there_is_no_place_for_only_where_the_default_has_no_row():
    with pytest.raises(Rejected):
        apply_update({"accounts": ACCOUNTS}, {"tier_accounts": {"default": {"only": {"child": "work"}}}})


def test_a_hierarchy_write_names_the_sides_of_only_it_sets_and_leaves_the_others():
    table = table_of(hierarchy=True, above=[])
    set_one = plan_hierarchy_write(table, MARK, parent="work", child="personal", label=None, known={},
                                   only={"child": "work"}).update
    assert set_one == {"tier_accounts": {"tiers": {MARK: {"parent": "work", "child": "personal", "hierarchy": True,
                                                          "only": {"child": "work"}}}}}
    both = plan_hierarchy_write(table, MARK, parent="work", child="personal", label="C", known={},
                                only={"parent": None, "child": "work"}).update
    assert both["tier_accounts"]["tiers"][MARK]["only"] == {"parent": None, "child": "work"}
    left = plan_hierarchy_write(table, MARK, parent="work", child="personal", label=None, known={}).update
    assert "only" not in left["tier_accounts"]["tiers"][MARK]
    default = plan_hierarchy_write(table, None, parent="work", child="work", label=None, known={},
                                   only={"parent": "personal"}).update
    assert default["tier_accounts"]["default"] == {"parent": "work", "child": "work", "only": {"parent": "personal"}}


def test_a_row_tells_its_only_to_the_screen_and_resolves_it():
    row = TierAccounts("work", "personal", "L", only=OnlyAccounts(child="work"))
    assert row.only.to_dict() == {"child": "work"} and row.resolved().child == "work"
