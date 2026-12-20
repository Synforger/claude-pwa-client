"""The hooks and the overview around a warm's turn (`routes/hooks.py`, `routes/overview.py`): the turn rings no push
and shows no work, its cost goes to the log, and a prompt that is not a warm makes the turn an ordinary one."""
from __future__ import annotations

import threading

from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend._common.state as state_mod
import backend.routes.hooks as hooks_router
import backend.routes.overview as overview
from backend.cache_warm import warm_mark
from backend.cache_warm.warm_envelope import warm_envelope
from backend.tests.routes.test_hooks_router import captured_pushes, fake_agents, fake_bindings  # noqa: F401

CLAUDE_SID = "claude-internal-uuid"


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(hooks_router.router)
    return TestClient(app)


def _stop(client: TestClient, cwd: str) -> dict:
    return client.post("/hooks/event", json={"hook_event_name": "Stop", "session_id": CLAUDE_SID, "cwd": cwd,
                                             "last_assistant_message": "warm-ok"}).json()


def _prompt(client: TestClient, cwd: str, text: str) -> None:
    client.post("/hooks/event", json={"hook_event_name": "UserPromptSubmit", "session_id": CLAUDE_SID, "cwd": cwd,
                                      "prompt": text})


def test_the_stop_of_a_warm_s_turn_rings_nothing_and_logs_its_cost(fake_agents, fake_bindings, captured_pushes,
                                                                  monkeypatch):
    fake_bindings("primary", CLAUDE_SID)
    noted, seen = [], threading.Event()

    async def note_answered(session_id, started_at=None):
        noted.append((session_id, started_at is not None))
        seen.set()

    monkeypatch.setattr(hooks_router.warm_patrol, "note_answered", note_answered)
    warm_mark.add("primary")
    client = _client()
    assert _stop(client, fake_agents["cwd"]) == {"ok": True, "pushed": None, "held": "cache_warm"}
    assert captured_pushes == [] and not warm_mark.is_marked("primary")
    assert seen.wait(5) and noted == [("primary", True)]
    assert _stop(client, fake_agents["cwd"]) == {"ok": True, "pushed": "Stop"}     # the next turn rings again


def test_a_prompt_that_is_not_the_warm_takes_the_mark_off(fake_agents, fake_bindings, captured_pushes):
    fake_bindings("primary", CLAUDE_SID)
    client = _client()
    warm_mark.add("primary")
    _prompt(client, fake_agents["cwd"], warm_envelope(1, 4))
    assert warm_mark.is_marked("primary")
    _prompt(client, fake_agents["cwd"], "the operator's words")
    assert not warm_mark.is_marked("primary")
    assert _stop(client, fake_agents["cwd"]) == {"ok": True, "pushed": "Stop"}


def test_the_overview_shows_a_warm_s_turn_as_no_work(isolated_state):
    for sid in ("ses_w1", "ses_w2"):
        state_mod.stream_states[sid] = state_mod.StreamState(agent_id="a")
        state_mod.stream_states[sid].busy = True
        state_mod.sessions_meta[sid] = state_mod.SessionDef(id=sid, agent_id="a", title=sid, created_at=0)
    warm_mark.add("ses_w1")
    try:
        body = overview._build_sessions_overview()
        assert body["ses_w1"]["busy"] is False and body["ses_w2"]["busy"] is True
        assert overview.is_busy("ses_w1")                     # the patrols still see the turn
    finally:
        warm_mark.remove("ses_w1")
