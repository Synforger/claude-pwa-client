"""The table of accounts by tier: writing it changes which account the tabs belong to, never where they run; the doors
that write it name a tier by a tab and print no tier's path; a placed tier tab, a fork and a pin taken off follow it.

No tmux and no claude.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from starlette.testclient import TestClient

import backend._common.config as config_mod
from backend._common.state import SessionDef, SleepMark
from backend.accounts.tab_claim import claimed
from backend.routes import agent_messages
from backend.routes import sessions as sessions_mod
from backend.routes import settings as settings_route
from backend.tier_tabs import record, tier_tabs

AGENTS = {"agent_a": {"cwd": "/tmp", "display_name": "A", "launch_alias": "a", "launcher": True},
          "agent_ask": {"cwd": "/tmp", "display_name": "ASK", "launch_alias": "q", "launcher": True, "ask": True},
          "agent_plain": {"cwd": "/tmp", "display_name": "PLAIN"}}
ACCOUNTS = {
    "personal": {"display_name": "Personal", "env": {}},
    "work": {"display_name": "Work", "env": {"CLAUDE_CONFIG_DIR": "/nonexistent-work"},
             "fallback": {"to": "personal", "at_pct": 100}},
}
SECRET = "SecretClient"
TOP = f"tiers/{SECRET}"
SUB = f"{TOP}/tiers/S"


def mark(tier: str) -> str:
    return hashlib.sha256(tier.encode()).hexdigest()[:12]


class Env:
    def __init__(self, monkeypatch, tmp_path, state):
        self.state, self.path = state, tmp_path / "config.json"
        self.path.write_text(json.dumps({"uploads_tmp": str(tmp_path / "uploads"), "agents": AGENTS,
                                         "accounts": ACCOUNTS}, indent=2))
        monkeypatch.setattr(config_mod, "CONFIG_PATH", self.path)
        config_mod.get_config.cache_clear()

    def tab(self, sid: str, tier: str | None = TOP, agent: str = "agent_a", **fields) -> SessionDef:
        meta = SessionDef(id=sid, agent_id=agent, title=f"title of {sid}", created_at=0, tier=tier, **fields)
        self.state.sessions_meta[sid] = meta
        return meta

    def client(self, address: str | None = None) -> TestClient:
        app = FastAPI()
        app.include_router(settings_route.router)
        return TestClient(app, client=(address, 50000)) if address else TestClient(app)

    def post(self, **form):
        with self.client() as client:
            return client.post("/tier-accounts", data=form)

    def row(self, tab: str, parent: str, child: str = "personal"):
        return self.post(tab=tab, label="Company", parent=parent, child=child)

    def written(self) -> dict:
        return json.loads(self.path.read_text()).get("tier_accounts", {})


@pytest.fixture
def env(monkeypatch, tmp_path, isolated_state) -> Env:
    return Env(monkeypatch, tmp_path, isolated_state)


def homes(*tabs: SessionDef) -> list[tuple]:
    return [(meta.account_id, meta.fallback_from) for meta in tabs]


@pytest.fixture
def family(env):
    """The tabs of the tier `TOP` and below, and tabs the table of that tier does not reach or must not touch."""
    named = SimpleNamespace(
        awake=env.tab("ses_awake", account_id="personal"),
        default=env.tab("ses_default", account_id=None, tier=SUB),
        asleep=env.tab("ses_asleep", account_id="personal",
                       sleep=SleepMark(claude_sid="c", record="/r/c.jsonl", slept_at=1, account_id="personal")),
        moved=env.tab("ses_moved", account_id="personal", fallback_from="work"),
        there=env.tab("ses_there", account_id="work"),
        pinned=env.tab("ses_pinned", account_id="personal", account_pinned=True),
        child=env.tab("ses_child", account_id="personal", child=True, parent_id="ses_awake"),
        other=env.tab("ses_other", tier="tiers/Else", account_id="personal"),
        asked=env.tab("ses_asked", agent="agent_ask", account_id="personal"),
        plain=env.tab("ses_plain", agent="agent_plain", account_id="personal"),
        unknown=env.tab("ses_unknown", tier=None, account_id="personal"),
    )
    return named


UNTOUCHED = ("pinned", "child", "other", "asked", "plain", "unknown")


def test_writing_a_row_changes_only_the_account_the_tabs_of_the_tier_belong_to(env, family):
    before = {name: homes(getattr(family, name)) for name in UNTOUCHED}
    answer = env.row("ses_awake", "work")
    assert answer.status_code == 200, answer.text
    assert answer.json()["applied"] == {"rewritten": 3, "unchanged": 2, "pinned": 1, "kept": 1, "busy": 0}
    assert homes(family.awake, family.default, family.asleep, family.moved, family.there) == [
        ("personal", "work"), (None, "work"), ("personal", "work"), ("personal", "work"), ("work", None)]
    # a sleeping tab still reopens the conversation it was put to sleep with
    assert family.asleep.sleeping_claude_sid() == "c"
    assert {name: homes(getattr(family, name)) for name in UNTOUCHED} == before
    assert env.state._load_sessions_meta()["ses_awake"].fallback_from == "work"


def test_writing_the_same_row_again_changes_nothing_and_writing_it_back_removes_the_mark(env, family):
    env.row("ses_awake", "work")
    again = env.row("ses_awake", "work").json()["applied"]
    assert again == {"rewritten": 0, "unchanged": 5, "pinned": 1, "kept": 1, "busy": 0}
    env.row("ses_awake", "personal")
    assert homes(family.awake, family.default, family.asleep, family.moved) == [
        ("personal", None), (None, None), ("personal", None), ("personal", None)]
    assert homes(family.there) == [("work", "personal")]          # it runs on work and goes back at its next break


def test_a_tab_another_feature_works_on_is_counted_and_taken_the_next_time(env, family):
    with claimed(family.awake.id) as mine:
        assert mine
        assert env.row("ses_awake", "work").json()["applied"]["busy"] == 1
    assert family.awake.fallback_from is None
    assert env.row("ses_awake", "work").json()["applied"]["rewritten"] == 1


def test_the_default_speaks_for_the_tiers_without_a_row(env, family):
    env.row("ses_awake", "work")
    answer = env.post(default="true", parent="work", child="work")
    assert answer.status_code == 200, answer.text
    assert family.other.fallback_from == "work" and family.unknown.fallback_from is None


def test_removing_a_row_leaves_the_tabs_where_the_default_puts_them(env, family):
    env.post(default="true", parent="personal", child="personal")
    env.row("ses_awake", "work")
    answer = env.post(tab="ses_awake", remove="true")
    assert answer.json()["removed"] is True and answer.json()["label"] == "Company"
    assert env.written()["tiers"] == {} and family.awake.fallback_from is None
    assert env.post(tab="ses_awake", remove="true").json()["removed"] is False


def test_no_answer_and_no_log_line_carries_the_path_of_a_tier(env, family, caplog):
    caplog.set_level(logging.INFO)
    answers = [env.row("title of ses_awake", "work"), env.row("ses_awake", "nobody"),
               env.post(tab="ses_awake", remove="true")]
    with env.client() as client:
        answers.append(client.put("/settings", json={"tier_accounts": {"tiers": {TOP: {"parent": "work"}}}}))
        answers.append(client.put("/settings", json={"tier_accounts": {TOP: "work"}}))
        answers.append(client.get("/settings"))
    assert [a.status_code for a in answers] == [200, 400, 200, 400, 400, 200]
    for answer in answers:
        assert SECRET not in answer.text
    assert SECRET not in env.path.read_text() and SECRET not in caplog.text
    assert env.written()["tiers"] == {}


@pytest.mark.parametrize("form, status, code", [
    ({"tab": "ses_nobody", "label": "L", "parent": "work", "child": "work"}, 404, "agent_message_unknown_receiver"),
    ({"tab": "ses_unknown", "label": "L", "parent": "work", "child": "work"}, 409, "tier_account_no_tier"),
    ({"tab": "ses_asked", "label": "L", "parent": "work", "child": "work"}, 409, "tier_account_not_taken"),
    ({"tab": "ses_awake", "parent": "work", "child": "work"}, 400, "tier_account_no_row"),
    ({"tab": "ses_awake", "label": "L", "parent": "work"}, 400, "tier_account_no_row"),
    ({"tab": "ses_awake"}, 400, "tier_account_bad_request"),
    ({"default": "true", "tab": "ses_awake", "parent": "work", "child": "work"}, 400, "tier_account_bad_request"),
    ({"tab": "ses_awake", "label": "L", "parent": "wrok", "child": "work"}, 400, "settings_rejected"),
])
def test_a_request_that_cannot_be_written_changes_nothing(env, family, form, status, code):
    answer = env.post(**form)
    assert answer.status_code == status and answer.json()["detail"]["code"] == code
    assert env.written() == {} and family.awake.fallback_from is None


def test_only_a_caller_on_this_machine_may_use_the_door(env, family):
    with env.client("100.64.0.7") as far:
        answer = far.post("/tier-accounts", data={"default": "true", "parent": "work", "child": "work"})
    assert answer.status_code == 403 and env.written() == {}


def test_the_settings_screen_reads_the_table_and_writes_a_row_under_a_tab_s_mark(env, family):
    with env.client() as client:
        shown = client.get("/settings").json()["tier_accounts"]
        assert shown["default"] == {"parent": None, "child": "personal", "only": {},
                                    "resolved": {"parent": None, "child": "personal"}}
        assert shown["tiers"] == {}
        assert shown["tab_marks"]["ses_awake"] == mark(TOP) and shown["tab_marks"]["ses_default"] == mark(SUB)
        assert set(shown["tab_marks"]) == {"ses_awake", "ses_default", "ses_asleep", "ses_moved", "ses_there",
                                           "ses_pinned", "ses_other"}
        row = {"label": "Company", "parent": "work", "child": "personal"}
        saved = client.put("/settings", json={"tier_accounts": {"tiers": {mark(TOP): row}}}).json()
        gives = {"only": {}, "resolved": {"parent": "work", "child": "personal"}}
        assert saved["tier_accounts"]["tiers"] == {mark(TOP): {**row, "hierarchy": False, **gives}}
        assert saved["tier_accounts_applied"] == {"rewritten": 3, "unchanged": 2, "pinned": 1, "kept": 1, "busy": 0}
        # one field of a row, then the row away
        changed = client.put("/settings", json={"tier_accounts": {"tiers": {mark(TOP): {"child": "work"}}}}).json()
        assert changed["tier_accounts"]["tiers"][mark(TOP)] == {
            **row, "child": "work", "hierarchy": False, "only": {}, "resolved": {"parent": "work", "child": "work"}}
        gone = client.put("/settings", json={"tier_accounts": {"tiers": {mark(TOP): None}}}).json()
        assert gone["tier_accounts"]["tiers"] == {}
        untouched = client.put("/settings", json={"child_sessions_max": 3}).json()
    assert "tier_accounts_applied" not in untouched


@pytest.mark.parametrize("update", [
    {"tiers": {"0123456789ab": {"parent": "work", "child": "work"}}},                      # no label
    {"tiers": {"0123456789ab": {"label": "L", "parent": "work"}}},                         # no child
    {"tiers": {"0123456789ab": {"label": "L", "parent": "gone", "child": "work"}}},        # no such account
    {"tiers": {"0123456789ab": "work"}},
    {"default": {"parent": "work"}},
])
def test_the_settings_refuse_a_table_the_client_would_not_use(env, update):
    with env.client() as client:
        answer = client.put("/settings", json={"tier_accounts": update})
    assert answer.status_code == 400 and answer.json()["detail"]["code"] == "settings_rejected"
    assert env.written() == {}


@pytest.mark.parametrize("tier, expected", [(TOP, "work"), (SUB, "work"), ("tiers/Else", "personal")])
def test_a_placed_tier_tab_belongs_to_the_account_its_tier_names(env, monkeypatch, tmp_path, tier, expected):
    monkeypatch.setattr(record, "TIER_TABS_PATH", tmp_path / "tier_tabs.json")
    env.tab("ses_root", tier="normal", account_id="personal")
    env.row_tab = env.tab("ses_top", account_id="personal", account_pinned=True)
    assert env.row("ses_top", "work").status_code == 200
    assert tier_tabs.place_tab("agent_a", tier).account_id == expected


def test_without_a_table_a_placed_tier_tab_takes_the_account_of_the_tier_above(env, monkeypatch, tmp_path):
    monkeypatch.setattr(record, "TIER_TABS_PATH", tmp_path / "tier_tabs.json")
    env.tab("ses_top", account_id="work")
    assert tier_tabs.place_tab("agent_a", SUB).account_id == "work"


def test_the_choice_of_the_account_of_a_tab_s_children_is_kept_and_cleared_with_null(env):
    tab = env.tab("ses_t")
    assert sessions_mod.patch_session(tab.id, {"child_account": "work"})["child_account"] == "work"
    assert env.state._load_sessions_meta()[tab.id].child_account == "work"
    sessions_mod.patch_session(tab.id, {"title": "Named"})
    assert tab.child_account == "work"                       # a request that says nothing of it leaves it
    assert sessions_mod.patch_session(tab.id, {"child_account": None})["child_account"] is None


@pytest.mark.parametrize("value", ["gone", "", 3])
def test_an_unknown_account_for_the_children_is_refused_and_nothing_changes(env, value):
    tab = env.tab("ses_t", child_account="work")
    with pytest.raises(HTTPException) as refused:
        sessions_mod.patch_session(tab.id, {"title": "Renamed", "child_account": value})
    assert refused.value.status_code == 400 and refused.value.detail["code"] == "unknown_account"
    assert (tab.child_account, tab.title) == ("work", "title of ses_t")


@pytest.mark.parametrize("is_child, expected", [(False, ("work", "personal")), (True, ("work", None))])
def test_a_tab_whose_pin_is_taken_off_belongs_to_the_account_of_its_tier_again(env, is_child, expected):
    # the parent takes `parent` of the row, a child takes `child`; the tab's own `child_account` is for its children
    env.tab("ses_x", account_pinned=True)
    env.row("ses_x", "personal", child="work")
    tab = env.tab("ses_t", account_id="work", account_pinned=True, child=is_child, child_account="personal")
    sessions_mod.patch_session(tab.id, {"account_pinned": False})
    assert tab.account_pinned is False and (tab.account_id, tab.fallback_from) == expected


def test_taking_a_pin_off_without_a_table_leaves_the_account(env):
    tab = env.tab("ses_t", account_id="work", account_pinned=True)
    sessions_mod.patch_session(tab.id, {"account_pinned": False})
    assert (tab.account_pinned, tab.account_id, tab.fallback_from) == (False, "work", None)


def test_a_pin_is_not_taken_off_while_the_tab_is_being_moved(env):
    env.tab("ses_x", account_pinned=True)
    env.row("ses_x", "personal")
    tab = env.tab("ses_t", account_id="work", account_pinned=True)
    with claimed(tab.id):
        with pytest.raises(HTTPException) as refused:
            sessions_mod.patch_session(tab.id, {"account_pinned": False, "title": "Renamed"})
    assert refused.value.detail["code"] == "account_busy"
    assert (tab.account_pinned, tab.fallback_from, tab.title) == (True, None, "title of ses_t")


@pytest.fixture
def fork(monkeypatch):
    """Forks a tab with no record written and no terminal started. → the new tab's row."""
    from backend.terminal import routes as terminal_routes  # noqa: PLC0415
    from backend.jsonl import routes as jsonl_routes  # noqa: PLC0415

    async def fake_ensure(session_id, **_):
        return None

    monkeypatch.setattr(terminal_routes, "ensure_pty_session_for", fake_ensure)
    monkeypatch.setattr(jsonl_routes, "request_sid_tail_reset", lambda sid: None)
    monkeypatch.setattr(sessions_mod, "write_lineage", lambda *a, **k: SimpleNamespace(claude_id="new"))
    return lambda sid: asyncio.run(sessions_mod.fork_session(sid, {"from_uuid": "u"}, sid))


def test_a_fork_opens_children_as_its_source_does_and_stays_held_to_the_parent_s_account(env, fork):
    env.tab("ses_t", account_id="personal", child_account="work", parent_home="work", child=True)
    forked = fork("ses_t")
    assert (forked["child_account"], forked["parent_home"]) == ("work", "work")


def test_a_fork_of_a_tab_on_the_fallback_belongs_where_its_source_does(env, fork, monkeypatch):
    settings = json.loads(env.path.read_text())
    settings["agent_message_peers"] = {"home": {"url": "http://100.64.0.7:8765", "address": "100.64.0.7",
                                                "accounts": ["personal"]}}
    env.path.write_text(json.dumps(settings))
    config_mod.get_config.cache_clear()
    monkeypatch.setattr(agent_messages, "running_claudes", lambda: {})
    monkeypatch.setattr(agent_messages, "_read_panes", lambda ids: {})
    monkeypatch.setattr(agent_messages, "_reachable_in", lambda panes, sid: True)
    env.tab("ses_own", account_id="personal")
    env.tab("ses_t", account_id="personal", fallback_from="work", fallback_copy="/copy.jsonl", account_pinned=True)

    forked = fork("ses_t")

    # the pin is not copied, nor the record written for the source's move (a later move would delete it)
    assert (forked["account_id"], forked["fallback_from"], forked["account_pinned"], forked["fallback_copy"]) == (
        "personal", "work", False, None)
    app = FastAPI()
    app.include_router(agent_messages.router)
    with TestClient(app) as here:
        sent = here.post("/agent-messages", data={"to": "home:ses_far", "from": forked["id"], "text": "x"})
    assert sent.status_code == 403 and sent.json()["detail"]["code"] == "agent_message_peer_not_allowed"
    with TestClient(app, client=("100.64.0.7", 50000)) as there:
        listed = [tab["id"] for tab in there.get(agent_messages.PEER_TABS_PATH).json()["tabs"]]
    assert listed == ["ses_own"]
