"""Words the operator types in the chat of a tab are typed into that tab, also when the tab is at work: the operator steers a tab that works
with "stop" and "and this too", and a fork would keep that from it. Only "to the conversation" of a row of Deck forks a tab
(`deck/doors/row_conversation.py`)."""
from __future__ import annotations

import asyncio

import backend.routes.sessions as sessions_routes
import backend.terminal.routes as routes


def test_words_typed_in_the_chat_of_a_tab_at_work_go_to_that_tab_and_no_fork_is_made(monkeypatch):
    typed: list[tuple[str, dict]] = []

    async def pty_send(session_id, payload, idempotency_key=None, **_):
        typed.append((session_id, payload))
        return {"ok": True}

    async def no_window_answered(_sid, _word):
        return False

    forks: list[tuple] = []

    async def no_fork(*args, **kwargs):
        forks.append((args, kwargs))
        raise RuntimeError("a fork was asked for")

    monkeypatch.setattr(routes, "pty_send", pty_send)
    monkeypatch.setattr(routes, "is_voice_open", lambda _sid: False)
    monkeypatch.setattr(routes, "uses_launcher", lambda _sid: False)
    monkeypatch.setattr(routes, "_is_in_a_turn", lambda _sid: True)
    monkeypatch.setattr(routes.window_answer, "answer_with_word", no_window_answered)
    monkeypatch.setattr(routes, "_note_operator_send", lambda *_: None)
    monkeypatch.setattr(sessions_routes, "open_fork", no_fork)
    answer = asyncio.run(routes.pty_send_from_person("ses_busy", {"text": "stop, and do this too", "enter": True}, "key-1"))
    assert forks == [] and answer == {"ok": True}
    assert typed == [("ses_busy", {"text": "stop, and do this too", "enter": True})]
