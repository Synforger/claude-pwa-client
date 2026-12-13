"""The doors of the operator's words ask `send_redirect` whether the words go to another tab (a fork of the tab at work): when they do, the
answer of that send is the door's answer and nothing is typed into the tab; an answer to a question, a repeat of nothing and a send with
no maker wired go to the tab as they did."""
from __future__ import annotations

import asyncio

import pytest

import backend.terminal.routes as routes
from backend.terminal import send_redirect


@pytest.fixture(autouse=True)
def door(monkeypatch):
    typed: list[tuple[str, dict]] = []

    async def pty_send(session_id, payload, idempotency_key=None, **_):
        typed.append((session_id, payload))
        return {"ok": True}

    async def no_window_answered(_sid, _word):
        return False

    monkeypatch.setattr(routes, "pty_send", pty_send)
    monkeypatch.setattr(routes, "is_voice_open", lambda _sid: False)
    monkeypatch.setattr(routes, "uses_launcher", lambda _sid: False)
    monkeypatch.setattr(routes.window_answer, "answer_with_word", no_window_answered)
    monkeypatch.setattr(routes, "_note_operator_send", lambda *_: None)
    yield typed
    send_redirect.wire(None)


def _send(tab: str, payload: dict, key: str | None = None) -> dict:
    return asyncio.run(routes.pty_send_from_person(tab, payload, key))


def _wire(answer: dict | None) -> list[tuple[str, str, str | None]]:
    asked: list[tuple[str, str, str | None]] = []

    async def redirect(tab_id, text, send_key):
        asked.append((tab_id, text, send_key))
        return answer

    send_redirect.wire(redirect)
    return asked


def test_words_the_maker_sends_to_a_fork_are_answered_with_the_fork_and_not_typed_into_the_tab(door):
    asked = _wire({"ok": True, "forked_to": "ses_fork", "forked_session": {"id": "ses_fork"}})
    answer = _send("ses_busy", {"text": "Another thing", "enter": True}, "key-1")
    assert answer["forked_to"] == "ses_fork" and answer["forked_session"] == {"id": "ses_fork"}
    assert asked == [("ses_busy", "Another thing", "key-1")] and door == []


def test_words_the_maker_leaves_go_to_the_tab(door):
    asked = _wire(None)
    assert _send("ses_busy", {"text": "Another thing", "enter": True}) == {"ok": True}
    assert len(asked) == 1 and door == [("ses_busy", {"text": "Another thing", "enter": True})]


def test_an_answer_to_a_question_a_key_and_text_with_no_enter_are_never_offered_to_the_maker(door):
    asked = _wire({"ok": True, "forked_to": "ses_fork"})
    _send("ses_busy", {"text": "1", "enter": True, "answers_choice": True})
    _send("ses_busy", {"key": "Escape"})
    _send("ses_busy", {"text": "half"})
    assert asked == [] and len(door) == 3


def test_with_no_maker_wired_the_words_go_to_the_tab(door):
    send_redirect.wire(None)
    assert _send("ses_busy", {"text": "Another thing", "enter": True}) == {"ok": True}
    assert len(door) == 1
