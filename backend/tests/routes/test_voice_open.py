"""人の送信の口で backend が付ける 2 つの印: `[voice]` = 送る側が声で入れたと言った文、 `[aloud]` = そのタブの返事の
声が点いている時の文。

返事の声が点いている = どれかの画面の 🔊 が点いている (= 統合 stream の op=voice で宣言) か、 app の通話が返事を声にして
いる。 🎙 だけでは点いていない。 別のタブからの連絡と自動の入れ替えは印の無い口を直に使い、 声が点いている間は
UserPromptSubmit の hook がその事を 1 行で agent へ伝える。
"""
from __future__ import annotations

import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.routes.agent_messages as agent_messages
import backend.routes.rollover as rollover_routes
import backend.rollover.rollover as rollover
import backend.routes.unified_stream as us
import backend.terminal.receipt as receipt
import backend.terminal.routes as routes
from backend._common import state
from backend.speech.speech import ALOUD_CONTEXT
from backend.routes import hooks as hooks_router
from backend.tests.routes.test_hooks_router import fake_agents, fake_bindings  # noqa: F401 (= hook の用意を使い回す)


@pytest.fixture(autouse=True)
def nothing_lit(monkeypatch):
    for name in ("speakers_by_conn", "mics_by_conn"):
        monkeypatch.setattr(state, name, {})
        monkeypatch.setattr(us, name, getattr(state, name))
    monkeypatch.setattr(state, "calls_by_conn", {})
    monkeypatch.setattr(state, "calls_reading_aloud", set())
    us._conns.clear()
    yield
    us._conns.clear()


def _control(conn_id: str, body: dict) -> dict:
    us._conns.setdefault(conn_id, us.UnifiedConn(conn_id=conn_id))
    return asyncio.run(us.stream_unified_control(conn_id, {"op": "voice", **body}))


def _declare(conn_id: str, speakers: list[str], mics: list[str] | None = None) -> dict:
    return _control(conn_id, {"speakers": speakers, "mics": mics or []})


def _call(sid: str, *, reading_aloud: bool) -> None:
    state.calls_by_conn["pc-1"] = sid
    if reading_aloud:
        state.calls_reading_aloud.add(sid)


# --- どこで点いているか ----------------------------------------------------------------------------------------

def test_a_screen_s_speaker_reads_the_tab_aloud_until_it_declares_none():
    assert not state.is_read_aloud("ses_a")
    assert _declare("screen-1", ["ses_a"], ["ses_b"]) == {"ok": True, "speakers": ["ses_a"], "mics": ["ses_b"]}
    assert state.is_read_aloud("ses_a")
    assert not state.is_read_aloud("ses_b")   # its microphone only
    _declare("screen-1", [])
    assert not state.is_read_aloud("ses_a")
    assert state.speakers_by_conn == {} and state.mics_by_conn == {}


def test_a_screen_of_the_older_form_is_read_as_both_lit():
    assert _control("old", {"sids": ["ses_a"]}) == {"ok": True, "speakers": ["ses_a"], "mics": ["ses_a"]}
    assert state.is_read_aloud("ses_a")
    _control("old", {"sids": []})
    assert not state.is_read_aloud("ses_a")


def test_another_screen_keeps_the_tab_read_aloud():
    _declare("mac", ["ses_a"])
    _declare("iphone", [])
    assert state.is_read_aloud("ses_a")


def test_an_app_call_reads_the_tab_aloud_only_while_its_speech_is_on():
    _call("ses_a", reading_aloud=False)
    assert not state.is_read_aloud("ses_a")
    state.calls_reading_aloud.add("ses_a")
    assert state.is_read_aloud("ses_a")
    del state.calls_by_conn["pc-1"]
    assert not state.is_read_aloud("ses_a")   # no call is left to read it


# --- 人の送信の口 ---------------------------------------------------------------------------------------------

@pytest.fixture
def sent(monkeypatch) -> list[dict]:
    """人の送信の口が中身の口 (= pty_send) へ渡した payload と欄 voice。"""
    got: list[dict] = []

    async def fake_pty_send(session_id, payload, idempotency_key=None, *, voice=None, **_):
        got.append({**payload, "passed_voice": voice})
        return {"ok": True}

    monkeypatch.setattr(routes, "pty_send", fake_pty_send)
    return got


def _send_from_person(payload: dict) -> None:
    asyncio.run(routes.pty_send_from_person("ses_a", payload, None))


@pytest.mark.parametrize("voice, speaker, typed", [
    (None, False, "聞こえる？"),
    (None, True, "[aloud] 聞こえる？"),
    ("conversation", False, "[voice] 聞こえる？"),
    ("conversation", True, "[voice] [aloud] 聞こえる？"),
    ("input", False, "[voice] 聞こえる？"),
    ("input", True, "[voice] [aloud] 聞こえる？"),
    ("shout", False, "聞こえる？"),
])
def test_the_marks_come_from_the_voice_field_and_from_a_lit_speaker(sent, voice, speaker, typed):
    _declare("mac", ["ses_a"] if speaker else [], ["ses_a"])   # a lit microphone adds no mark
    _send_from_person({"text": "聞こえる？", "enter": True, **({"voice": voice} if voice else {})})
    assert sent[-1]["text"] == typed
    assert sent[-1]["passed_voice"] == (voice if voice in ("conversation", "input") else None)


def test_typed_text_is_marked_while_the_app_call_reads_aloud(sent):
    _call("ses_a", reading_aloud=True)
    _send_from_person({"text": "聞こえる？", "enter": True})
    assert sent[-1]["text"] == "[aloud] 聞こえる？"


def test_marked_special_and_unsent_text_is_left_alone(sent):
    _declare("mac", ["ses_a"])
    for text in ("[aloud] もう付いている", "/compact", "! ls", "# 覚えておいて"):
        _send_from_person({"text": text, "enter": True})
        assert sent[-1]["text"] == text
    _send_from_person({"text": "3", "enter": False, "voice": "conversation"})
    assert sent[-1]["text"] == "3" and sent[-1]["passed_voice"] is None
    _send_from_person({"key": "Escape"})
    assert "text" not in sent[-1]


def test_messages_from_other_tabs_and_the_rollover_use_the_unmarked_door():
    assert receipt.pty_send is routes.pty_send
    assert rollover.pty_send is routes.pty_send
    assert rollover_routes.pty_send is routes.pty_send


def test_a_photo_sent_without_text_is_marked_and_keeps_its_voice_field(monkeypatch):
    _declare("mac", ["ses_a"])
    bodies: list[tuple[str, str | None]] = []

    async def fake_send_body(session_id, text, key=None, *, voice=None, **_):
        bodies.append((text, voice))
        return {"ok": True}

    async def ready(_sid):
        return True

    async def saved(_files, _sid):
        return [{"name": "photo.jpg", "path": "/tmp/uploads/photo.jpg"}]

    async def not_launched(_sid, _text, _send_id=None, **_):
        return None

    monkeypatch.setattr(routes, "_require_session", lambda _sid: None)
    monkeypatch.setattr(routes, "wait_ready", ready)
    monkeypatch.setattr(routes, "save_to_tmp", saved)
    monkeypatch.setattr(routes, "launch_with_first_message", not_launched)
    monkeypatch.setattr(routes, "_send_body", fake_send_body)
    asyncio.run(routes.pty_send_with_files("ses_a", text="", files=[], idempotency_key=None))
    asyncio.run(routes.pty_send_with_files("ses_a", text="", files=[], idempotency_key=None, voice="conversation"))
    assert bodies == [("[aloud] [添付ファイル: /tmp/uploads/photo.jpg]", None),
                      ("[voice] [aloud] [添付ファイル: /tmp/uploads/photo.jpg]", "conversation")]


# --- 人の発話でない turn ---------------------------------------------------------------------------------------

def _prompt_submit(client: TestClient, prompt: str, cwd: str, reply: str | None = None):
    payload = {"hook_event_name": "UserPromptSubmit", "session_id": "claude-uuid", "cwd": cwd, "prompt": prompt}
    return client.post("/hooks/event" + (f"?reply={reply}" if reply else ""), json=payload)


@pytest.fixture
def hook_client(fake_agents, fake_bindings, monkeypatch):  # noqa: F811
    fake_bindings("ses_a", "claude-uuid")
    monkeypatch.setattr(hooks_router.rollover, "turn_started", lambda _sid: None)
    app = FastAPI()
    app.include_router(hooks_router.router)
    return TestClient(app), fake_agents["cwd"]


def test_a_turn_that_is_not_the_person_hears_that_the_reply_is_read_aloud(hook_client):
    client, cwd = hook_client
    _declare("mac", ["ses_a"])
    response = _prompt_submit(client, "Another Claude session sent a message: ...", cwd)
    assert response.json()["context"] == ALOUD_CONTEXT and ALOUD_CONTEXT.startswith("[aloud] ")
    text = _prompt_submit(client, "Another Claude session sent a message: ...", cwd, reply="text")
    assert text.text == ALOUD_CONTEXT


@pytest.mark.parametrize("prompt", ["[voice] 明日の予定は", "[aloud] 明日の予定は", "[voice] [aloud] 明日の予定は"])
def test_a_marked_prompt_gets_no_line(hook_client, prompt):
    client, cwd = hook_client
    _declare("mac", ["ses_a"])
    assert "context" not in _prompt_submit(client, prompt, cwd).json()


def test_a_tab_with_no_lit_speaker_gets_no_line(hook_client):
    client, cwd = hook_client
    _declare("mac", [], ["ses_a"])
    assert "context" not in _prompt_submit(client, "Another Claude session sent a message: ...", cwd).json()
    assert _prompt_submit(client, "Another Claude session sent a message: ...", cwd, reply="text").text == ""
