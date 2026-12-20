"""The hierarchies of the table of accounts by tier: a hierarchy's save gives all the tiers inside it its accounts and
removes the rows of single tiers inside it, and only those; the `default` does the same for the tiers no hierarchy holds;
a row without `above` is read from the tabs; the tabs are written as after any write of the table; `tabs tier-account
--hierarchy` and `--default` take the same way. No tmux and no claude.
"""
from __future__ import annotations

import json
import logging

import pytest

import backend._common.config as config_mod
from backend.tests.accounts.test_tier_accounts import Env, SECRET, mark

COMPANY = f"tiers/{SECRET}"
ALPHA = f"{COMPANY}/tiers/Alpha"
OTHER = "tiers/Other"
MINE = "tiers/Mine"
GAMMA = f"{MINE}/tiers/Gamma"


def row(label: str, parent: str = "personal", child: str = "personal", **more) -> dict:
    return {"label": label, "parent": parent, "child": child, **more}


#: Two hierarchies, a single tier inside each, and one single tier no hierarchy holds
TABLE = {
    "default": {"parent": "personal", "child": "personal"},
    "tiers": {
        mark(COMPANY): row("Company", "work", hierarchy=True, above=[]),
        mark(ALPHA): row("Alpha", "work", above=[mark(COMPANY)]),
        mark(MINE): row("Mine", hierarchy=True, above=[]),
        mark(GAMMA): row("Gamma", above=[mark(MINE)]),
        mark(OTHER): row("Other", above=[]),
    },
}


@pytest.fixture
def env(monkeypatch, tmp_path, isolated_state) -> Env:
    return Env(monkeypatch, tmp_path, isolated_state)


def seed(env: Env, table: dict) -> None:
    data = json.loads(env.path.read_text())
    data["tier_accounts"] = table
    env.path.write_text(json.dumps(data, indent=2))
    config_mod.get_config.cache_clear()


def save(env: Env, hierarchy: str, parent: str = "personal", child: str = "personal", **more):
    with env.client() as client:
        return client.post("/settings/tier-accounts/hierarchy",
                           json={"hierarchy": hierarchy, "parent": parent, "child": child, **more})


def kept(env: Env) -> set[str]:
    return set(env.written()["tiers"])


def test_a_hierarchy_s_save_removes_the_single_rows_inside_it_and_no_other_row(env):
    seed(env, TABLE)
    answer = save(env, mark(COMPANY), "personal", "work")
    assert answer.status_code == 200, answer.text
    assert answer.json()["removed_rows"] == 1 and answer.json()["hierarchy"] == mark(COMPANY)
    # the row inside is gone; the hierarchy's own row, the other hierarchy with its row, and the row outside stay
    assert kept(env) == {mark(COMPANY), mark(MINE), mark(GAMMA), mark(OTHER)}
    written = env.written()["tiers"][mark(COMPANY)]
    assert (written["parent"], written["child"], written["hierarchy"], written["label"]) == ("personal", "work", True, "Company")
    assert env.written()["tiers"][mark(GAMMA)] == TABLE["tiers"][mark(GAMMA)]


def test_the_default_s_save_removes_the_single_rows_no_hierarchy_holds(env):
    seed(env, TABLE)
    answer = save(env, "default", "work", "work")
    assert answer.status_code == 200, answer.text
    assert answer.json()["removed_rows"] == 1 and answer.json()["hierarchy"] == "default"
    assert kept(env) == {mark(COMPANY), mark(ALPHA), mark(MINE), mark(GAMMA)}
    assert env.written()["default"] == {"parent": "work", "child": "work"}


def test_a_row_without_above_is_read_from_the_tabs_and_is_written_its_above(env):
    old = {key: {name: value for name, value in row_.items() if name != "above"}
           for key, row_ in TABLE["tiers"].items()}
    gone = row("Gone")                                         # a tier no tab works in: inside no hierarchy
    seed(env, {**TABLE, "tiers": {**old, mark("tiers/Gone"): gone}})
    env.tab("ses_alpha", tier=ALPHA)
    env.tab("ses_gamma", tier=GAMMA)
    assert save(env, "default").json()["removed_rows"] == 2   # Other (no tab) and Gone: the tabs tell Alpha and Gamma
    assert kept(env) == {mark(COMPANY), mark(ALPHA), mark(MINE), mark(GAMMA)}
    assert env.written()["tiers"][mark(ALPHA)]["above"] == [mark(COMPANY)]
    assert env.written()["tiers"][mark(GAMMA)]["above"] == [mark(MINE)]
    # now the row is read by what was written: the hierarchy takes Alpha with it
    assert save(env, mark(COMPANY)).json()["removed_rows"] == 1
    assert mark(ALPHA) not in kept(env)


def test_a_hierarchy_that_holds_a_row_without_above_removes_it_when_the_tabs_tell(env):
    seed(env, {**TABLE, "tiers": {**TABLE["tiers"], mark(ALPHA): row("Alpha", "work")}})
    env.tab("ses_alpha", tier=ALPHA)
    assert save(env, mark(COMPANY)).json()["removed_rows"] == 1
    assert mark(ALPHA) not in kept(env)


def test_a_save_puts_the_table_onto_the_tabs_as_every_write_does(env):
    seed(env, TABLE)
    awake = env.tab("ses_awake", tier=COMPANY, account_id="personal")
    inside = env.tab("ses_inside", tier=ALPHA, account_id="personal")
    pinned = env.tab("ses_pinned", tier=COMPANY, account_id="personal", account_pinned=True)
    child = env.tab("ses_child", tier=COMPANY, account_id="personal", child=True, parent_id="ses_awake")
    outside = env.tab("ses_outside", tier=OTHER, account_id="personal")
    answer = save(env, mark(COMPANY), "work", "personal").json()
    assert answer["applied"] == {"rewritten": 2, "unchanged": 1, "pinned": 1, "kept": 1, "busy": 0}
    # the row of Alpha is gone, so its tab takes the hierarchy's; the tab account is only written, never moved
    assert (awake.fallback_from, inside.fallback_from, outside.fallback_from) == ("work", "work", None)
    assert (pinned.fallback_from, child.fallback_from) == (None, None)
    assert (awake.account_id, inside.account_id) == ("personal", "personal")


def test_a_hierarchy_is_made_from_a_row_that_is_not_there_only_with_a_name(env):
    seed(env, {"tiers": {}})
    env.tab("ses_company", tier=COMPANY)
    refused = save(env, mark(COMPANY))
    assert refused.status_code == 404 and refused.json()["detail"]["code"] == "tier_hierarchy_unknown"
    assert env.written()["tiers"] == {}
    assert save(env, mark(COMPANY), "work", "personal", label="Company").status_code == 200
    assert env.written()["tiers"][mark(COMPANY)] == row("Company", "work", hierarchy=True, above=[])


def test_a_row_written_gets_the_above_of_its_tier_when_a_tab_tells_it(env):
    seed(env, {"tiers": {}})
    env.tab("ses_alpha", tier=ALPHA)
    with env.client() as client:
        assert client.put("/settings", json={"tier_accounts": {"tiers": {mark(ALPHA): row("Alpha")}}}).status_code == 200
        assert client.put("/settings", json={"tier_accounts": {"tiers": {mark(OTHER): row("Other")}}}).status_code == 200
    tiers = env.written()["tiers"]
    assert tiers[mark(ALPHA)]["above"] == [mark(COMPANY)]
    assert "above" not in tiers[mark(OTHER)]                   # no tab works there: nothing is made up


def test_tabs_tier_account_hierarchy_and_default_take_the_same_way(env):
    seed(env, TABLE)
    env.tab("ses_company", tier=COMPANY)
    answer = env.post(tab="ses_company", hierarchy="true", label="Company side", parent="work", child="personal")
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert (body["hierarchy"], body["default"], body["removed_rows"], body["label"]) == (True, False, 1, "Company side")
    assert mark(ALPHA) not in kept(env) and env.written()["tiers"][mark(COMPANY)]["hierarchy"] is True
    default = env.post(default="true", parent="personal", child="personal").json()
    assert (default["default"], default["hierarchy"], default["removed_rows"]) == (True, False, 1)
    assert mark(OTHER) not in kept(env)
    # a plain row stays a row: nothing else is removed
    seed(env, TABLE)
    plain = env.row("ses_company", "work").json()
    assert plain["removed_rows"] == 0 and mark(ALPHA) in kept(env)


@pytest.mark.parametrize("body, status, code", [
    ({"hierarchy": "not-a-mark", "parent": "work", "child": "work"}, 400, "tier_hierarchy_bad_request"),
    ({"hierarchy": "default", "parent": "work"}, 400, "tier_hierarchy_bad_request"),
    ({"hierarchy": "default", "parent": "work", "child": "work", "label": 3}, 400, "tier_hierarchy_bad_request"),
    ({"parent": "work", "child": "work"}, 400, "tier_hierarchy_bad_request"),
    ({"hierarchy": "default", "parent": "wrok", "child": "work"}, 400, "settings_rejected"),
    ({"hierarchy": mark(COMPANY), "parent": "work", "child": "gone"}, 400, "settings_rejected"),
    ({"hierarchy": "0123456789ab", "parent": "work", "child": "work"}, 404, "tier_hierarchy_unknown"),
])
def test_a_save_that_cannot_be_written_removes_nothing(env, body, status, code):
    seed(env, TABLE)
    with env.client() as client:
        answer = client.post("/settings/tier-accounts/hierarchy", json=body)
    assert answer.status_code == status and answer.json()["detail"]["code"] == code
    assert env.written() == TABLE


def test_the_settings_screen_reads_which_rows_are_hierarchies(env):
    seed(env, TABLE)
    with env.client() as client:
        shown = client.get("/settings").json()["tier_accounts"]["tiers"]
    assert {key: value["hierarchy"] for key, value in shown.items()} == {
        mark(COMPANY): True, mark(ALPHA): False, mark(MINE): True, mark(GAMMA): False, mark(OTHER): False}
    assert all("above" not in value for value in shown.values())


@pytest.mark.parametrize("field, value", [("hierarchy", "yes"), ("above", "0123456789ab"), ("above", ["short"])])
def test_the_settings_refuse_a_hierarchy_flag_or_an_above_that_is_not_one(env, field, value):
    seed(env, TABLE)
    with env.client() as client:
        answer = client.put("/settings", json={"tier_accounts": {"tiers": {mark(OTHER): {field: value}}}})
    assert answer.status_code == 400 and env.written() == TABLE


def test_no_answer_and_no_log_line_carries_the_path_of_a_tier(env, caplog):
    caplog.set_level(logging.INFO)
    seed(env, TABLE)
    env.tab("ses_company", tier=COMPANY)
    answers = [save(env, mark(COMPANY)), save(env, "default"),
               env.post(tab="ses_company", hierarchy="true", label="L", parent="work", child="personal")]
    assert [a.status_code for a in answers] == [200, 200, 200]
    assert all(SECRET not in a.text for a in answers)
    assert SECRET not in env.path.read_text() and SECRET not in caplog.text
