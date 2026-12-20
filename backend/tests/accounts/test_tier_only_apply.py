"""`only` of the table of accounts by tier put onto the tabs: the one formula for the account a tab belongs to
(`home_for`) for a tab, a child, a fork and a child whose parent is gone; the tabs the rewrite leaves (the pin, a child
`--account` named, a child opened before those marks); and the doors that write `only`. Writing only changes which
account a tab belongs to, never where it runs.

No tmux and no claude.
"""
from __future__ import annotations

import logging

import pytest

from backend.accounts import tier_accounts
from backend.accounts.tier_account_settings import read_table
from backend.routes import sessions as sessions_mod
from backend.tests.accounts.test_tier_accounts import SECRET, SUB, TOP, Env, env, mark  # noqa: F401

PARENT = "ses_parent"


def homes(*tabs) -> list[tuple]:
    return [(meta.account_id, meta.fallback_from) for meta in tabs]


def write_row(env, **fields):
    """The row of `TOP`: its tabs belong to work and their children to personal, with `fields` (`only`) on it."""
    response = env.client().put("/settings", json={"tier_accounts": {"tiers": {
        mark(TOP): {"label": "Company", "parent": "work", "child": "personal", **fields}}}})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def tabs(env):
    """A parent, its children (one `--account` named, one orphan, one old, one forced-named), a fork of a child."""
    parent = env.tab(PARENT, account_id="personal", child_account="work")
    plain = env.tab("ses_plain", account_id="personal", child=True, parent_id=PARENT, parent_home="work")
    named = env.tab("ses_named", account_id="personal", child=True, parent_id=PARENT, parent_home="work",
                    account_named=True)
    orphan = env.tab("ses_orphan", account_id="personal", child=True, parent_id="ses_gone", parent_home="work")
    old = env.tab("ses_old", account_id="personal", child=True, parent_id=PARENT)
    fork = env.tab("ses_fork", account_id="personal", parent_id="ses_plain", parent_home="work")
    return parent, plain, named, orphan, old, fork


def test_a_row_that_keeps_the_parent_on_personal_writes_that_and_moves_nothing(env):
    awake, there = env.tab("ses_a", account_id="personal"), env.tab("ses_b", account_id="work")
    answer = write_row(env, only={"parent": "personal"})
    assert homes(awake, there) == [("personal", None), ("work", "personal")]      # work goes back at its next break
    assert answer["tier_accounts_applied"]["rewritten"] == 1
    assert answer["tier_accounts"]["tiers"][mark(TOP)]["resolved"] == {"parent": "personal", "child": "personal"}
    assert env.client().put("/settings", json={"tier_accounts": {"tiers": {mark(TOP): {"only": None}}}}).status_code == 200
    assert homes(awake, there) == [("personal", "work"), ("work", None)]          # taking it off gives the row's value back


def test_a_child_belongs_to_what_its_tier_forces_else_its_parent_s_choice_else_the_tier(env, tabs):
    parent, plain, named, orphan, old, fork = tabs
    answer = write_row(env)
    # the parent chose work for its children; the fork follows the child it was made from
    assert homes(plain, fork) == [("personal", "work")] * 2
    assert (named.fallback_from, orphan.fallback_from, old.fallback_from) == (None, None, None)
    assert answer["tier_accounts_applied"] == {"rewritten": 3, "unchanged": 0, "pinned": 0, "kept": 3, "busy": 0}
    parent.child_account = None
    assert write_row(env)["tier_accounts_applied"]["rewritten"] == 2
    assert homes(plain, fork) == [("personal", None)] * 2                         # the table's own value for children
    assert plain.parent_home == fork.parent_home == "work"                       # what the parent belonged to stays


def test_a_parent_choice_that_is_not_an_account_of_the_settings_is_not_followed(env, tabs):
    parent, plain, *_ = tabs
    parent.child_account = "gone"
    write_row(env, child="work")
    assert plain.fallback_from == "work"                                         # the table's own value for children
    write_row(env)
    assert plain.fallback_from is None


def test_only_for_the_children_overrides_the_parent_s_choice_and_reaches_a_child_without_a_parent(env, tabs):
    parent, plain, named, orphan, old, fork = tabs
    answer = write_row(env, only={"child": "work"})
    assert homes(plain, fork, orphan) == [("personal", "work")] * 3
    assert (named.fallback_from, old.fallback_from) == ("work", None)             # named differs from only: written; old: left
    assert named.account_named is False                                           # it is no longer the account it was named to
    assert answer["tier_accounts_applied"] == {"rewritten": 5, "unchanged": 0, "pinned": 0, "kept": 1, "busy": 0}
    again = write_row(env, only={"child": "work"})["tier_accounts_applied"]
    assert again == {"rewritten": 0, "unchanged": 5, "pinned": 0, "kept": 1, "busy": 0}       # the same result again


def test_a_named_child_on_the_account_the_tier_forces_is_left(env, tabs):
    named = tabs[2]
    answer = write_row(env, only={"child": "personal"})
    assert named.fallback_from is None and named.account_named is True
    assert answer["tier_accounts_applied"]["kept"] == 2                           # the named one and the old one


def test_a_pin_put_on_after_the_first_look_still_keeps_the_tab_where_it_is(env, monkeypatch):
    tab = env.tab("ses_p", account_id="personal")
    real = tier_accounts.home_for

    def pin_then_answer(meta, table):
        meta.account_pinned = True                       # the operator pins it between the look and the claim
        return real(meta, table)
    monkeypatch.setattr(tier_accounts, "home_for", pin_then_answer)
    answer = write_row(env)
    assert tab.fallback_from is None and answer["tier_accounts_applied"]["pinned"] == 1


def test_the_pin_of_the_operator_is_kept_not_counted_as_kept(env):
    tab = env.tab("ses_p", account_id="personal", account_pinned=True)
    applied = write_row(env, only={"parent": "work"})["tier_accounts_applied"]
    assert tab.fallback_from is None and (applied["pinned"], applied["kept"]) == (1, 0)


def test_a_sleeping_tab_and_a_tab_that_runs_elsewhere_are_written_without_being_moved(env):
    away = env.tab("ses_away", account_id="work", fallback_from="personal")
    write_row(env, only={"parent": "work"})
    assert homes(away) == [("work", None)]                                        # it runs on work and now belongs to it


def test_unpinning_a_child_takes_the_account_its_tier_forces_and_clears_the_name(env, tabs):
    named = tabs[2]
    named.account_id, named.account_pinned = "work", True
    write_row(env, only={"child": "personal"})
    assert named.fallback_from is None and named.account_pinned is True
    sessions_mod.patch_session(named.id, {"account_pinned": False})
    assert (named.account_pinned, named.account_id, named.fallback_from, named.account_named) == (
        False, "work", "personal", False)


def test_unpinning_an_orphan_child_without_a_forced_account_leaves_where_it_is(env, tabs):
    orphan = tabs[3]
    orphan.account_pinned, orphan.account_id = True, "work"
    write_row(env)
    sessions_mod.patch_session(orphan.id, {"account_pinned": False})
    assert (orphan.account_pinned, orphan.account_id, orphan.fallback_from) == (False, "work", None)


def test_a_fork_whose_source_chain_ends_in_no_child_is_left_alone(env):
    fork = env.tab("ses_fork", account_id="personal", parent_id="ses_gone", parent_home="work")
    write_row(env)
    assert fork.fallback_from is None
    assert write_row(env, only={"child": "work"})["tier_accounts_applied"]["rewritten"] == 1
    assert fork.fallback_from == "work"


# the doors

def only(env, **form):
    answer = env.post(**form)
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_the_command_sets_each_side_of_only_and_the_row_keeps_its_values(env):
    env.tab("ses_a", account_id="personal")
    env.row("ses_a", "work")
    body = only(env, tab="ses_a", only_child="work")
    assert (body["parent"], body["child"], body["only"]) == ("work", "personal", {"child": "work"})
    assert body["resolved"] == {"parent": "work", "child": "work"}
    both = only(env, tab="ses_a", only_parent="personal")
    assert both["only"] == {"parent": "personal", "child": "work"}                 # a side left out stays
    assert env.written()["tiers"][mark(TOP)]["only"] == {"parent": "personal", "child": "work"}
    off = only(env, tab="ses_a", only_child="none")
    assert off["only"] == {"parent": "personal"} and off["resolved"] == {"parent": "personal", "child": "personal"}
    assert only(env, tab="ses_a", only_parent="none")["only"] == {}
    assert "only" not in env.written()["tiers"][mark(TOP)]


def test_a_row_written_again_with_its_label_parent_and_child_keeps_its_only(env):
    env.tab("ses_a", account_id="personal")
    env.row("ses_a", "work")
    only(env, tab="ses_a", only_child="work")
    assert env.row("ses_a", "work").json()["only"] == {"child": "work"}


def test_a_hierarchy_alone_writes_the_row_as_it_is_and_the_tabs_follow(env):
    tab = env.tab("ses_a", account_id="personal")
    env.row("ses_a", "work")
    body = only(env, tab="ses_a", hierarchy="true")
    assert (body["parent"], body["child"], body["label"], body["hierarchy"]) == ("work", "personal", "Company", True)
    assert env.written()["tiers"][mark(TOP)]["hierarchy"] is True and tab.fallback_from == "work"
    assert only(env, tab="ses_a", hierarchy="true", only_parent="personal")["resolved"]["parent"] == "personal"
    assert tab.fallback_from is None


def test_the_default_alone_writes_it_as_it_is_and_only_goes_on_it(env):
    env.post(default="true", parent="personal", child="personal")
    body = only(env, default="true", only_child="work")
    assert (body["parent"], body["child"], body["only"]) == ("personal", "personal", {"child": "work"})
    assert body["resolved"] == {"parent": "personal", "child": "work"}
    assert env.written()["default"] == {"parent": "personal", "child": "personal", "only": {"child": "work"}}
    assert only(env, default="true")["only"] == {"child": "work"}


@pytest.mark.parametrize("form", [
    {"tab": "ses_a", "only_child": "work"},                                   # no row of that tier yet
    {"default": "true", "only_child": "work"},                                # no default yet
    {"tab": "ses_a", "hierarchy": "true"},
])
def test_only_without_a_row_to_put_it_on_is_refused_and_nothing_is_written(env, form):
    env.tab("ses_a", account_id="personal")
    answer = env.post(**form)
    assert answer.status_code == 400 and answer.json()["detail"]["code"] == "tier_account_no_row"
    assert env.written() == {}


@pytest.mark.parametrize("form", [
    {"tab": "ses_a", "only_child": "gone"}, {"tab": "ses_a", "only_parent": "default"}])
def test_an_only_that_is_not_an_account_is_refused(env, form):
    env.tab("ses_a", account_id="personal")
    env.row("ses_a", "work")
    before = env.written()
    answer = env.post(**form)
    assert answer.status_code == 400 and answer.json()["detail"]["code"] == "settings_rejected"
    assert env.written() == before


def test_a_removal_takes_no_only(env):
    env.tab("ses_a", account_id="personal")
    assert env.post(tab="ses_a", remove="true", only_child="work").status_code == 400


def test_the_hierarchy_door_takes_only_with_both_sides_the_screen_sends(env):
    env.tab("ses_a", account_id="personal")
    env.row("ses_a", "work")
    with env.client() as client:
        saved = client.post("/settings/tier-accounts/hierarchy", json={
            "hierarchy": mark(TOP), "parent": "work", "child": "personal", "only": {"parent": None, "child": "work"}})
        assert saved.status_code == 200, saved.text
        assert saved.json()["only"] == {"child": "work"} and saved.json()["resolved"] == {"parent": "work",
                                                                                          "child": "work"}
        kept = client.post("/settings/tier-accounts/hierarchy", json={
            "hierarchy": mark(TOP), "parent": "work", "child": "personal"})
        assert kept.json()["only"] == {"child": "work"}                          # a request that says nothing leaves it
        off = client.post("/settings/tier-accounts/hierarchy", json={
            "hierarchy": mark(TOP), "parent": "work", "child": "personal", "only": {"parent": None, "child": None}})
        assert off.json()["only"] == {}
        bad = client.post("/settings/tier-accounts/hierarchy", json={
            "hierarchy": mark(TOP), "parent": "work", "child": "personal", "only": {"colour": "work"}})
    assert bad.status_code == 400 and bad.json()["detail"]["code"] == "tier_hierarchy_bad_request"


def test_the_screen_reads_only_and_what_each_tab_needs_of_it(env, tabs):
    env.tab("ses_other", tier="tiers/Else", account_id="personal")
    write_row(env, only={"child": "work"})
    with env.client() as client:
        shown = client.get("/settings").json()["tier_accounts"]
    assert shown["tiers"][mark(TOP)]["only"] == {"child": "work"}
    assert shown["tiers"][mark(TOP)]["resolved"] == {"parent": "work", "child": "work"}
    assert shown["tab_accounts"][PARENT] == {"child_forced": "work", "unpin_to": "work", "pin_to": "work"}
    assert shown["tab_accounts"]["ses_plain"] == {"child_forced": "work", "unpin_to": "work", "pin_to": "work"}
    assert shown["tab_accounts"]["ses_old"] == {"child_forced": "work", "unpin_to": "work", "pin_to": None}
    assert shown["tab_accounts"]["ses_other"] == {"child_forced": None, "unpin_to": None, "pin_to": None}
    assert "ses_plain" not in shown["tab_marks"] and PARENT in shown["tab_marks"]


def test_no_answer_and_no_log_line_names_the_tier_when_only_is_written(env, caplog):
    caplog.set_level(logging.INFO)
    env.tab("ses_a", account_id="personal")
    env.row("ses_a", "work")
    answers = [env.post(tab="ses_a", only_child="work"), env.post(tab="ses_a", only_child="gone"),
               env.post(tab="ses_a", hierarchy="true")]
    for answer in answers:
        assert SECRET not in answer.text
    assert SECRET not in caplog.text and SECRET not in env.path.read_text()
    assert read_table().rows[mark(TOP)].only.child == "work"


# what reads the table around the rewrite

def test_a_tab_is_kept_only_where_it_belongs_to_the_account_its_tier_keeps_it_on(env, tabs):
    from backend.accounts.account_kept import kept_account, keeps_home
    parent, plain, named, orphan, old, fork = tabs
    write_row(env, only={"parent": "personal", "child": "work"})
    away = env.tab("ses_away", account_id="work", account_pinned=True)
    assert (kept_account(parent), kept_account(plain), kept_account(orphan)) == ("personal", "work", "work")
    assert keeps_home(parent) is True and keeps_home(plain) is True and keeps_home(fork) is True
    assert keeps_home(named) is True and named.account_named is False       # the tier took the place of its name
    assert keeps_home(away) is False                                         # the pin keeps it on work, not the tier
    assert keeps_home(env.tab("ses_else", tier="tiers/Else", account_id="personal")) is False
    assert keeps_home(env.tab("ses_unknown", tier=None, account_id="personal")) is False
    # `default` keeps the tabs of the tiers no row covers, but not a tab of an agent the table does not speak for
    write_row(env)
    assert env.post(default="true", parent="personal", child="personal", only_parent="personal").status_code == 200
    assert keeps_home(env.tab("ses_else2", tier="tiers/Else", account_id="personal")) is True
    assert keeps_home(env.tab("ses_asked", tier="tiers/Else", agent="agent_ask", account_id="personal")) is False


def test_a_tier_tab_placed_for_a_tier_that_keeps_its_tabs_on_an_account_belongs_to_it(env, monkeypatch, tmp_path):
    from backend.tier_tabs import record, tier_tabs
    monkeypatch.setattr(record, "TIER_TABS_PATH", tmp_path / "tier_tabs.json")
    env.tab("ses_root", tier="normal", account_id="personal")
    env.tab("ses_top", account_id="personal")
    write_row(env, only={"parent": "personal"})
    assert tier_tabs.place_tab("agent_a", SUB).account_id == "personal"
    write_row(env, only={"parent": None})
    assert tier_tabs.place_tab("agent_a", f"{SUB}/tiers/X").account_id == "work"


def test_a_fork_of_a_named_child_is_named_too_and_a_rewrite_leaves_it(env, tabs, monkeypatch):
    named = tabs[2]
    assert named.account_named is True
    from types import SimpleNamespace
    import asyncio
    from backend.terminal import routes as terminal_routes
    from backend.jsonl import routes as jsonl_routes

    async def fake_ensure(session_id, **_):
        return None
    monkeypatch.setattr(terminal_routes, "ensure_pty_session_for", fake_ensure)
    monkeypatch.setattr(jsonl_routes, "request_sid_tail_reset", lambda sid: None)
    monkeypatch.setattr(sessions_mod, "write_lineage", lambda *a, **k: SimpleNamespace(claude_id="new"))
    forked = asyncio.run(sessions_mod.fork_session(named.id, {"from_uuid": "u"}, named.id))
    assert (forked["account_named"], forked["parent_home"]) == (True, "work")
    write_row(env)
    assert env.state.sessions_meta[forked["id"]].fallback_from is None


def test_a_rewrite_leaves_where_a_child_may_talk_to_other_machines_as_it_was(env, tabs):
    from backend.routes.agent_messages import allowed_for_peer
    plain = tabs[1]
    peer = {"accounts": ["personal"]}
    assert allowed_for_peer(peer, plain.id) is False                          # it belongs to personal, its parent to work
    write_row(env, only={"child": "personal"})
    assert (plain.fallback_from, plain.parent_home) == (None, "work") and allowed_for_peer(peer, plain.id) is False


def test_the_screen_says_where_a_pin_would_send_a_tab_back_to(env):
    moved = env.tab("ses_moved", account_id="personal", fallback_from="work")
    home = env.tab("ses_home", account_id="work")
    pinned = env.tab("ses_pinned", account_id="personal", fallback_from="work", account_pinned=True)
    write_row(env)
    with env.client() as client:
        shown = client.get("/settings").json()["tier_accounts"]["tab_accounts"]
    assert shown[moved.id]["pin_to"] == "work"                       # it runs on personal and belongs to work
    assert shown[home.id]["pin_to"] is None and shown[pinned.id]["pin_to"] is None


def test_hierarchy_alone_on_a_row_whose_values_were_never_put_onto_the_tabs_moves_the_children_and_spares_the_rest(env):
    """The moment of the deployment: the row (parent and child work, no only) is in the settings already, the children
    still belong to personal, and the command is `--hierarchy` with nothing else."""
    import json  # noqa: PLC0415
    import backend._common.config as config_mod  # noqa: PLC0415
    written = json.loads(env.path.read_text())
    written["tier_accounts"] = {"tiers": {mark(TOP): {"label": "Company", "parent": "work", "child": "work"}}}
    env.path.write_text(json.dumps(written))
    config_mod.get_config.cache_clear()
    parent = env.tab(PARENT, account_id="work")
    plain = env.tab("ses_plain", account_id="personal", child=True, parent_id=PARENT, parent_home="work")
    pinned = env.tab("ses_pinned", account_id="personal", child=True, parent_id=PARENT, parent_home="work",
                     account_pinned=True)
    named = env.tab("ses_named", account_id="personal", child=True, parent_id=PARENT, parent_home="work",
                    account_named=True)
    old = env.tab("ses_old", account_id="personal", child=True, parent_id=PARENT)

    body = only(env, tab=PARENT, hierarchy="true")

    assert body["applied"] == {"rewritten": 1, "unchanged": 1, "pinned": 1, "kept": 2, "busy": 0}
    assert (parent.account_id, parent.fallback_from) == ("work", None)
    assert (plain.account_id, plain.fallback_from, plain.parent_home, plain.account_named) == (
        "personal", "work", "work", False)                           # it belongs to work now and moves at its next break
    assert pinned.fallback_from is None and named.fallback_from is None and old.fallback_from is None
