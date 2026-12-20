"""When a tab lands and how the conversation list hears of it and of the pins: a turn that ends lands the tab (a warm's
turn does not), a message the operator sends lands it (a key, a repeat and a message from another tab do not), the time
is kept across a restart, and the list and the overview carry it with the tab's pin (`routes/hooks.py`,
`terminal/routes.py`, `routes/sessions.py`, `routes/overview.py`, `_common/tab_landing.py`)."""
from __future__ import annotations

import asyncio
import json

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

import backend._common.state as state_mod
import backend.routes.hooks as hooks_router
import backend.routes.overview as overview
from backend._common import list_pins
from backend._common.tab_landing import note_landed
from backend.cache_warm import warm_mark
from backend.tests.routes.test_hooks_router import captured_pushes, fake_agents, fake_bindings  # noqa: F401

CLAUDE_SID = "claude-internal-uuid"


@pytest.fixture
def sessions_mod():
    """The sessions route, imported when a test runs (the suite's configuration is put in place only once a test has
    started)."""
    import backend.routes.sessions as module  # noqa: PLC0415
    return module


@pytest.fixture
def tab(isolated_state):
    return isolated_state.register_session("agent_a", title="T")


@pytest.fixture
def pty_routes(monkeypatch):
    """The send doors of the screen, with the typing replaced by an answer the test chooses."""
    import backend.terminal.routes as module  # noqa: PLC0415
    answers = {"result": {"ok": True}}

    async def pty_send(session_id, payload, idempotency_key=None, **kwargs):
        return answers["result"]

    monkeypatch.setattr(module, "pty_send", pty_send)
    monkeypatch.setattr(module, "is_voice_open", lambda sid: False)
    module.answers = answers
    return module


def _send(pty_routes, tab, payload) -> None:
    asyncio.run(pty_routes.pty_send_from_person(tab.id, payload))


def _stop(client: TestClient, cwd: str) -> None:
    client.post("/hooks/event", json={"hook_event_name": "Stop", "session_id": CLAUDE_SID, "cwd": cwd,
                                      "last_assistant_message": "done"})


def _hook_client() -> TestClient:
    app = FastAPI()
    app.include_router(hooks_router.router)
    return TestClient(app)


def test_a_new_tab_has_not_landed(tab, sessions_mod):
    assert tab.landed_at is None and sessions_mod.session_row(tab)["landed_at"] is None


def test_the_end_of_a_turn_lands_the_tab_and_the_end_of_a_warm_s_turn_does_not(
        isolated_state, fake_agents, fake_bindings, captured_pushes, monkeypatch):
    monkeypatch.setattr(isolated_state, "save_sessions_meta", lambda: None)
    fake_bindings("primary", CLAUDE_SID)
    tab = isolated_state.SessionDef(id="primary", agent_id="agent_a", title="P", created_at=0)
    isolated_state.sessions_meta["primary"] = tab
    client = _hook_client()
    warm_mark.add("primary")
    _stop(client, fake_agents["cwd"])
    assert tab.landed_at is None
    _stop(client, fake_agents["cwd"])
    assert tab.landed_at is not None


@pytest.mark.parametrize(("payload", "result", "lands"), [
    ({"text": "hello", "enter": True}, {"ok": True}, True),
    ({"text": "hello", "enter": True}, {"ok": True, "held": "window"}, True),
    ({"key": "Escape"}, {"ok": True}, False),
    ({"text": "1"}, {"ok": True}, False),
    ({"text": "hello", "enter": True}, {"ok": True, "deduped": True}, False),
    ({"text": "hello", "enter": True}, {"ok": False, "reason": "not_ready"}, False),
])
def test_a_message_the_operator_sends_lands_the_tab_and_a_key_a_repeat_or_a_failure_does_not(
        tab, pty_routes, monkeypatch, payload, result, lands):
    monkeypatch.setattr(state_mod, "save_sessions_meta", lambda: None)
    pty_routes.answers["result"] = result
    _send(pty_routes, tab, payload)
    assert (tab.landed_at is not None) is lands


def test_a_message_from_another_tab_does_not_land_the_tab_when_it_is_typed(tab, pty_routes):
    asyncio.run(pty_routes.pty_send(tab.id, {"text": "from a tab", "enter": True}, sender="ses_other"))
    assert tab.landed_at is None


def test_the_time_is_kept_across_a_restart_of_the_backend(tab):
    note_landed(tab.id, at=1234.5)
    assert json.loads(state_mod.SESSION_META_PATH.read_text())[0]["landed_at"] == 1234.5
    state_mod.sessions_meta.clear()
    state_mod.sessions_meta.update(state_mod._load_sessions_meta())
    assert state_mod.sessions_meta[tab.id].landed_at == 1234.5


def test_a_tab_that_is_gone_does_not_land(isolated_state):
    assert note_landed("ses_gone") is False


def test_the_list_and_the_overview_carry_the_landing_and_the_pin(tab, sessions_mod):
    note_landed(tab.id, at=99.0)
    sessions_mod.change_pin(tab.id, {"action": "pin", "folder": "agent_a/Platform"})
    row = sessions_mod.session_row(tab)
    assert (row["landed_at"], row["pin"], row["pin_folder"]) == (99.0, 0, "agent_a/Platform")
    seen = overview._build_sessions_overview()[tab.id]
    assert (seen["landed_at"], seen["pin"], seen["pin_folder"]) == (99.0, 0, "agent_a/Platform")


def test_the_four_moves_of_a_pin_go_through_the_door_and_the_pins_are_in_the_file(isolated_state, sessions_mod):
    first, second = (isolated_state.register_session("agent_a", title=t) for t in ("A", "B"))
    pin = lambda tab, action: sessions_mod.change_pin(tab.id, {"action": action, "folder": ""})   # noqa: E731
    pin(first, "pin")
    pin(second, "pin")
    assert (first.id, second.id) == tuple(reversed(list_pins.load()[""]))                          # second above first
    assert pin(first, "up")["pin"] == 0 and pin(first, "down")["pin"] == 1
    assert pin(first, "unpin") == {"ok": True, "pin": None, "pin_folder": None}
    assert list_pins.load() == {"": [second.id]}


@pytest.mark.parametrize(("body", "status"), [
    ({"action": "stick", "folder": "f"}, 400),
    ({"action": "pin", "folder": 3}, 400),
    ({"action": "pin", "folder": "x" * 513}, 400),
    ({"action": "up", "folder": "f"}, 409),
    ({"action": "unpin", "folder": "f"}, 409),
])
def test_a_wrong_request_to_the_pin_door_is_refused_and_nothing_is_pinned(tab, sessions_mod, body, status):
    with pytest.raises(HTTPException) as refused:
        sessions_mod.change_pin(tab.id, body)
    assert refused.value.status_code == status and list_pins.load() == {}


def test_a_fork_or_child_tab_is_not_pinned_because_it_goes_where_its_parent_is(tab, isolated_state, sessions_mod):
    child = isolated_state.register_session("agent_a", title="C", parent_id=tab.id)
    with pytest.raises(HTTPException) as refused:
        sessions_mod.change_pin(child.id, {"action": "pin", "folder": "f"})
    assert refused.value.status_code == 400 and list_pins.load() == {}


def test_landing_and_pinning_leave_the_order_of_the_list_the_backend_returns(isolated_state, sessions_mod):
    """`tabs list` reads this list, so the agents see the same order as before; only the screen reorders."""
    tabs = [isolated_state.register_session("agent_a", title=name) for name in ("A", "B", "C")]
    before = [row["id"] for row in sessions_mod.list_sessions()]
    note_landed(tabs[0].id, at=500.0)
    note_landed(tabs[2].id, at=900.0)
    sessions_mod.change_pin(tabs[1].id, {"action": "pin", "folder": "agent_a"})
    assert [row["id"] for row in sessions_mod.list_sessions()] == before == [tab.id for tab in tabs]
