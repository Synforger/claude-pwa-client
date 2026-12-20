"""The account a child tab starts on: what `--account` names, else the parent's own choice for its children, else the
table of accounts by tier, else the default account; and the line to other machines, which a child passes only when its
parent's account passes it too.

No tmux and no claude: starting the terminal and typing into it are replaced.
"""
from __future__ import annotations

import hashlib
import json

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend._common.config as config_mod
import backend.account_hold.new_conversation_account as new_conversation
from backend._common.state import SessionDef
from backend.cli import child_start
from backend.cli.child_start import child_start_text
from backend.routes import child_sessions as cs
from backend.routes.agent_messages import allowed_for_peer, peer_refusal_message
from backend.tests.account_hold.conftest import usage_row

AGENTS = {"agent_a": {"cwd": "/tmp", "display_name": "A", "launch_alias": "a", "launcher": True}}
ACCOUNTS = {
    "personal": {"display_name": "Personal", "env": {}, "hold": {"five_hour_at_pct": 95}},
    "work": {"display_name": "Work", "env": {"CLAUDE_CONFIG_DIR": "/nonexistent-work"},
             "fallback": {"to": "personal", "at_pct": 100, "ahead_pct": 5}},
}
TIER = "tiers/C/tiers/S"


def mark(tier: str) -> str:
    return hashlib.sha256(tier.encode()).hexdigest()[:12]


class Env:
    def __init__(self, monkeypatch, tmp_path, state):
        self.monkeypatch, self.tmp_path, self.state = monkeypatch, tmp_path, state
        self.rows: list[dict] = []
        self.usage(personal=10, work=10)
        self.configure()
        self.parent = SessionDef(id="ses_p", agent_id="agent_a", title="lead", created_at=0, account_id="work",
                                 tier=TIER)
        state.sessions_meta["ses_p"] = self.parent

    def configure(self, **values) -> None:
        path = self.tmp_path / "config.json"
        path.write_text(json.dumps({"uploads_tmp": str(self.tmp_path / "uploads"), "agents": AGENTS,
                                    "accounts": ACCOUNTS, **values}))
        self.monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
        config_mod.get_config.cache_clear()

    def usage(self, *, personal: int, work: int) -> None:
        self.rows = [usage_row("personal", five=personal, seven=10), usage_row("work", five=work, seven=10)]

    def open(self, account: str | None = None):
        app = FastAPI()
        app.include_router(cs.router)
        data = {"text": "build it", **({"account": account} if account is not None else {})}
        with TestClient(app) as client:
            return client.post("/sessions/ses_p/children", data=data)

    def child(self, account: str | None = None) -> SessionDef:
        answer = self.open(account)
        assert answer.status_code == 200, answer.text
        return self.state.sessions_meta[answer.json()["id"]]

    def children(self) -> list[SessionDef]:
        return [meta for meta in self.state.sessions_meta.values() if meta.child]


@pytest.fixture
def env(monkeypatch, tmp_path, isolated_state) -> Env:
    built = Env(monkeypatch, tmp_path, isolated_state)

    async def fake_ensure(session_id, **_):
        return None

    async def fake_send(session_id, payload, idempotency_key=None, **_):
        return {"ok": True}

    monkeypatch.setattr(cs, "ensure_pty_session_for", fake_ensure)
    monkeypatch.setattr(cs, "jsonl_path_for_session", lambda sid: None)
    monkeypatch.setattr(cs, "pty_send", fake_send)
    monkeypatch.setattr(new_conversation, "read_all_rate_limits_tail", lambda: built.rows)
    return built


def accounts_of(meta: SessionDef) -> tuple:
    return meta.account_id, meta.fallback_from, meta.account_pinned, meta.parent_home


def test_a_child_of_a_tab_on_another_account_starts_on_the_default_account(env):
    answer = env.open()
    child = env.state.sessions_meta[answer.json()["id"]]
    assert accounts_of(child) == ("personal", None, False, "work")
    # what `tabs list` prints for it, and what the screen lists
    assert answer.json()["account_id"] == "personal" and answer.json()["parent_home"] == "work"
    assert env.state._load_sessions_meta()[child.id].parent_home == "work"


def test_a_child_that_names_an_account_with_a_fallback_is_pinned_to_it(env):
    assert accounts_of(env.child("work")) == ("work", None, True, "work")


def test_the_named_account_holds_also_while_it_is_near_its_line(env):
    env.usage(personal=10, work=96)
    assert accounts_of(env.child("work")) == ("work", None, True, "work")


def test_naming_the_account_that_stops_at_its_line_pins_nothing(env):
    assert accounts_of(env.child("personal")) == ("personal", None, False, "work")


def test_the_parent_s_choice_for_its_children_comes_before_the_table_and_a_named_account_before_both(env):
    env.configure(tier_accounts={"default": {"parent": "personal", "child": "personal"}})
    env.parent.child_account = "work"
    assert accounts_of(env.child()) == ("work", None, False, "work")
    assert env.child("personal").account_id == "personal"


@pytest.mark.parametrize("rows, expected", [
    ({TIER: "work"}, "work"),                                     # the parent's own tier
    ({"tiers/C": "work"}, "work"),                             # only a tier above it
    ({"tiers/C": "work", TIER: "personal"}, "personal"),       # the longest wins
    ({"tiers/Other": "work"}, "personal"),                     # no row: `default`
    ({"normal": "work"}, "personal"),                             # `normal` holds no project
])
def test_the_row_of_the_parent_s_tier_names_the_account_of_its_children(env, rows, expected):
    table = {mark(tier): {"label": "L", "parent": "work", "child": child} for tier, child in rows.items()}
    env.configure(tier_accounts={"default": {"parent": "personal", "child": "personal"}, "tiers": table})
    assert env.child().account_id == expected


def test_without_a_default_in_the_table_a_child_of_another_tier_starts_on_the_default_account(env):
    env.configure(tier_accounts={"tiers": {mark("tiers/Other"): {"label": "L", "parent": "work", "child": "work"}}})
    assert env.child().account_id == "personal"


def test_a_child_that_belongs_to_the_other_account_starts_on_the_fallback_while_that_is_at_its_line(env):
    env.parent.account_id, env.parent.fallback_from = "personal", "work"
    env.parent.child_account = "work"
    assert accounts_of(env.child()) == ("work", None, False, "work")      # `fallback_from` is not inherited
    env.usage(personal=10, work=100)
    assert accounts_of(env.child()) == ("personal", "work", False, "work")


@pytest.mark.parametrize("parent_account", [None, "personal"])
def test_the_pin_is_inherited_when_the_child_belongs_to_the_account_of_its_parent(env, parent_account):
    env.parent.account_id, env.parent.account_pinned = parent_account, True
    assert accounts_of(env.child()) == ("personal", None, True, "personal")


def test_the_pin_is_not_inherited_onto_another_account(env):
    env.parent.account_pinned = True
    assert accounts_of(env.child()) == ("personal", None, False, "work")


def test_an_unknown_account_is_refused_before_a_tab_is_opened(env):
    answer = env.open("wrok")
    assert answer.status_code == 400
    detail = answer.json()["detail"]
    assert detail["code"] == "child_account_unknown" and detail["params"]["accounts"] == "personal, work"
    assert env.children() == []


def test_the_answer_says_that_a_child_over_the_hold_line_stops_at_once(env):
    env.usage(personal=97, work=10)
    assert env.open().json()["stops_at_once"] == {"account": "personal", "name": "Personal",
                                                  "instead": [{"id": "work", "name": "Work"}], "only": False}
    assert env.open("work").json()["stops_at_once"] is None
    env.usage(personal=10, work=10)
    assert env.open().json()["stops_at_once"] is None


def test_a_child_keeps_its_account_in_its_next_conversation_and_its_block_names_none(env):
    child = env.child("work")
    env.usage(personal=10, work=96)
    assert new_conversation.choose_account_for_new_conversation(child.id) is None
    assert child.account_id == "work" and child.child_settings == {}
    assert "account" not in child_start_text(TIER, child.child_settings, "task")


def test_a_child_passes_the_line_to_another_machine_only_when_its_parent_s_account_passes_it_too(env):
    peer = {"accounts": ["personal"]}
    child = env.child()
    assert child.account_id == "personal" and allowed_for_peer(peer, child.id) is False
    assert "work" in peer_refusal_message("home", child.id)
    assert allowed_for_peer({"accounts": ["personal", "work"]}, child.id) is True
    assert allowed_for_peer({}, child.id) is True
    # a child opened before the parent's account was kept is judged by its own
    child.parent_home = None
    assert allowed_for_peer(peer, child.id) is True


def test_the_parent_s_account_is_the_one_it_belongs_to_not_the_one_it_runs_on(env):
    env.parent.account_id, env.parent.fallback_from = "personal", "work"
    assert env.child().parent_home == "work"


def ask(env, account: str | None = None, session: str = "ses_p", headers: dict | None = None):
    app = FastAPI()
    app.include_router(cs.router)
    params = {"account": account} if account is not None else {}
    with TestClient(app) as client:
        return client.get(f"/sessions/{session}/child-account", params=params, headers=headers)


#: The default account is the one with a fallback, so that a child nothing names an account for can be moved too (an
#: account a fallback leads to may have none of its own)
DEFAULT_FALLS_BACK = {"personal": {**ACCOUNTS["personal"], "fallback": {"to": "work", "at_pct": 100}},
                      "work": {key: value for key, value in ACCOUNTS["work"].items() if key != "fallback"}}


@pytest.mark.parametrize("way, at_line, expected", [
    ("named", False, {"account": "work", "home": "work", "pinned": True, "override": None}),
    ("named", True, {"account": "work", "home": "work", "pinned": True, "override": None}),      # a pinned child does not move
    ("parent", False, {"account": "work", "home": "work", "pinned": False, "override": None}),
    ("parent", True, {"account": "personal", "home": "work", "pinned": False, "override": None}),
    ("table", False, {"account": "work", "home": "work", "pinned": False, "override": None}),
    ("table", True, {"account": "personal", "home": "work", "pinned": False, "override": None}),
    ("default", False, {"account": "personal", "home": "personal", "pinned": False, "override": None}),
    ("default", True, {"account": "work", "home": "personal", "pinned": False, "override": None}),
])
def test_the_question_names_the_account_a_child_opened_the_same_way_runs_on(env, way, at_line, expected):
    values: dict = {"accounts": DEFAULT_FALLS_BACK} if way == "default" else {}
    if way == "table":
        values["tier_accounts"] = {"tiers": {mark(TIER): {"label": "L", "parent": "work", "child": "work"}}}
    env.configure(**values)
    if way == "parent":
        env.parent.child_account = "work"
    if at_line:
        env.usage(**{"personal": 10, "work": 10, expected["home"]: 100})
    named = "work" if way == "named" else None

    answer = ask(env, named)
    assert answer.status_code == 200, answer.text
    assert answer.json() == expected
    child = env.child(named)
    assert (child.account_id, child.account_pinned) == (expected["account"], expected["pinned"])
    assert (child.fallback_from or child.account_id) == expected["home"]


def test_the_question_opens_no_tab_and_writes_nothing(env):
    env.parent.child_account = "work"
    env.usage(personal=10, work=100)
    env.state.save_sessions_meta()
    before = {sid: meta.to_dict() for sid, meta in env.state.sessions_meta.items()}
    # the bytes of the file, since a load fills the time a tab was made where the file has none
    stored = env.state.SESSION_META_PATH.read_bytes()

    assert ask(env).json()["account"] == "personal"
    assert {sid: meta.to_dict() for sid, meta in env.state.sessions_meta.items()} == before
    assert env.state.SESSION_META_PATH.read_bytes() == stored


def test_the_question_about_a_tab_that_does_not_exist_is_404(env):
    answer = ask(env, session="ses_gone")
    assert answer.status_code == 404 and answer.json()["detail"]["code"] == "child_session_unknown_parent"


def test_the_question_refuses_an_unknown_account_as_opening_does(env):
    asked, opened = ask(env, "wrok"), env.open("wrok")
    assert (asked.status_code, asked.json()) == (400, opened.json())


def test_the_question_is_for_this_machine_only(env):
    answer = ask(env, headers={"x-forwarded-for": "100.64.0.1"})
    assert answer.status_code == 403 and answer.json()["detail"]["code"] == "child_session_local_only"


def only_child(env, account: str, **row) -> None:
    """Make the tier of the parent force `account` on its children (`only.child`)."""
    env.configure(tier_accounts={"tiers": {mark(TIER): {"label": "L", "parent": "work", "child": "work",
                                                         "only": {"child": account}, **row}}})


def test_a_tier_that_forces_an_account_on_its_children_overrides_the_name_and_the_parent_s_choice_and_says_so(env):
    only_child(env, "personal")
    env.parent.child_account = "work"
    answer = env.open("work").json()
    child = env.state.sessions_meta[answer["id"]]
    assert accounts_of(child) == ("personal", None, False, "work") and child.account_named is False
    assert answer["account_override"] == "この階層は Personal のみなので Work を上書きしました"
    asked = ask(env, "work").json()
    assert (asked["account"], asked["pinned"], asked["override"]) == ("personal", False, answer["account_override"])
    assert env.state._load_sessions_meta()[child.id].account_named is False


def test_the_parent_s_choice_alone_is_overridden_and_said(env):
    only_child(env, "personal")
    env.parent.child_account = "work"
    assert env.open().json()["account_override"] == "この階層は Personal のみなので Work を上書きしました"


def test_naming_the_account_the_tier_forces_keeps_the_name_and_says_nothing(env):
    only_child(env, "work")
    answer = env.open("work").json()
    assert accounts_of(env.state.sessions_meta[answer["id"]]) == ("work", None, True, "work")
    assert env.state.sessions_meta[answer["id"]].account_named is True and answer["account_override"] is None
    only_child(env, "personal")
    named = env.open("personal").json()
    assert accounts_of(env.state.sessions_meta[named["id"]]) == ("personal", None, False, "work")
    assert env.state.sessions_meta[named["id"]].account_named is True and named["account_override"] is None


def test_a_forced_child_is_not_pinned_whatever_its_parent_is(env):
    env.parent.account_id, env.parent.account_pinned = "personal", True
    only_child(env, "personal")
    assert accounts_of(env.child()) == ("personal", None, False, "personal")


def test_a_child_of_a_tier_that_keeps_its_children_on_work_stays_on_work_near_the_line_of_work(env):
    env.usage(personal=10, work=97)
    only_child(env, "work")
    child = env.child()
    assert (child.account_id, child.fallback_from, child.account_pinned) == ("work", None, False)
    assert ask(env).json()["account"] == "work"
    env.configure()
    assert env.child().account_id == "personal"                                  # without it the fallback takes it


def test_a_child_that_is_forced_on_a_personal_over_its_line_is_told_it_waits_for_the_line(env):
    env.usage(personal=97, work=10)
    only_child(env, "personal")
    answer = env.open().json()
    assert answer["stops_at_once"] == {"account": "personal", "name": "Personal", "instead": [], "only": True}
    assert child_start.account_lines(answer) == (
        "\n  口座=personal\n  注意: この階層は Personal のみなので、Personal が線を下回るまでこの子は止まります。")


def test_the_line_about_an_override_is_printed_by_tabs_new():
    answer = {"account_id": "personal", "account_override": "この階層は Personal のみなので Work を上書きしました"}
    assert child_start.account_lines(answer) == "\n  口座=personal\n  この階層は Personal のみなので Work を上書きしました"


def test_a_child_named_to_an_account_without_a_fallback_is_marked_named_and_one_without_a_name_is_not(env):
    assert env.child("personal").account_named is True and env.child().account_named is False
