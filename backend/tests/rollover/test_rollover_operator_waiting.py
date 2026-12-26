"""Tests of the door that starts a tab again (`POST /sessions/{sid}/rollover`) while the operator talks to the tab:
it refuses with 409 `rollover_operator_waiting` while a prompt of the operator is not answered or a send of theirs is
on its way, and starts the tab again otherwise. Also the words of the asks to close and of the notice.

Written against the door alone (its form, the records, the holds and the operator's send door), so that the same file
runs against the code before the refusal existed, where every refusal here is answered 202. tmux and claude are not
started: the record is a file in tmp, and the restart and the typing are replaced.
"""
from __future__ import annotations

import asyncio
import functools
import json
import logging
import os
import time
from pathlib import Path

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend.jsonl.jsonl_watcher as jsonl_watcher
import backend.rollover.rollover as watch
import backend.terminal.first_message as first_message
import backend.terminal.routes as terminal_routes
from backend._common.state import SessionDef, StreamState
from backend.jsonl.jsonl_predicates import AGENT_MESSAGE_OPENING, CLIENT_NOTICE_OPENING
from backend.tests.ticket_answer_sample import ticket_answer_envelope
from backend.permission_window import window_hold
from backend.rollover.ahead_envelope import ahead_envelope
from backend.routes import rollover as ro

CONVERSATION = "7a7a7a7a-0000-4000-8000-00000000000c"
CLOSE = ro.close_envelope("ses_a", "context", 62, 0)
RELAYED = f'{AGENT_MESSAGE_OPENING}\n<agent-message from="tools" session="ses_b">\nhello\n</agent-message>'
OPERATOR_FIRST = ("If the operator talks to you while you are closing, stop closing, answer in this conversation and "
                  "end your turn.")
GO_ON_AFTER = ("go on with the close without waiting for their next word, unless they clearly told you not to close.")
HANDOVER = "tier=normal\nmode=continue"
# The restart itself (= the `tab` fixture puts a fake in its place for the door)
REAL_ROLL = ro._roll


def _prompt(text: str, at: str) -> dict:
    return {"type": "user", "origin": {"kind": "human"}, "timestamp": f"2026-12-08T{at}.000Z",
            "message": {"role": "user", "content": text}}


def _queued(text: str, at: str) -> dict:
    return {"type": "attachment", "timestamp": f"2026-12-08T{at}.000Z", "attachment": {
        "type": "queued_command", "commandMode": "prompt", "origin": {"kind": "human"}, "prompt": text}}


def _wrote(text: str, at: str, stop: str = "tool_use", **extra) -> dict:
    """An assistant row: the words written before a tool (`tool_use`) or the end of a turn (`end_turn`)."""
    return {"type": "assistant", "timestamp": f"2026-12-08T{at}.000Z", **extra,
            "message": {"model": "claude-opus", "stop_reason": stop, "content": [{"type": "text", "text": text}]}}


def _result(at: str) -> dict:
    return {"type": "user", "timestamp": f"2026-12-08T{at}.000Z",
            "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "content": "ok"}]}}


# 12-08 の形: 締めの頼みで始まった turn の途中に操作者の発話が積まれ、 道具の前の文が続いてから口を呼ぶ
CLOSING = [_prompt(CLOSE, "14:30:00"), _wrote("journal を書きます", "14:30:05"), _result("14:31:00"),
           _queued("待って、締める前にこれを見て", "14:41:00"), _wrote("起動し直しを打ちます", "14:41:05")]


@pytest.fixture
def tab(monkeypatch, tmp_path, isolated_state):
    """A tab whose record is `<CONVERSATION>.jsonl`, and the asks the door took (= the tab, the first message)."""
    isolated_state.sessions_meta["ses_a"] = SessionDef(id="ses_a", agent_id="agent_a", title="work", created_at=0)
    record = tmp_path / f"{CONVERSATION}.jsonl"
    record.write_text("", encoding="utf-8")
    monkeypatch.setattr(jsonl_watcher, "get_jsonl_for", lambda sid: record if sid == "ses_a" else None)
    monkeypatch.setattr("backend.terminal.tab_memo.tier_folder", lambda _sid: tmp_path / "tier")
    # The times of the operator's sends are kept per tab id for the backend's life: a test that sends must not leave one
    # newer than the next test's record.
    monkeypatch.setattr(terminal_routes, "_person_queued_at", {})
    monkeypatch.setattr(watch, "_refused", set())
    rolled: list = []

    def fake_roll(session_id, first):
        rolled.append((session_id, first))

        async def nothing():
            return None

        return nothing()

    monkeypatch.setattr(ro, "_roll", fake_roll)
    return type("Tab", (), {"record": record, "rolled": rolled})


def _write(record: Path, rows: list[dict]) -> None:
    with record.open("a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _ask(conversation: str | None = CONVERSATION):
    app = FastAPI()
    app.include_router(ro.router)
    form = {"text": HANDOVER, **({"conversation": conversation} if conversation is not None else {})}
    with TestClient(app) as client:
        return client.post("/sessions/ses_a/rollover", data=form)


def _refused(response) -> bool:
    return response.status_code == 409 and response.json()["detail"]["code"] == "rollover_operator_waiting"


# --- 答えていない発話 ---------------------------------------------------------------------------------------------


def test_a_prompt_queued_while_closing_and_followed_only_by_words_before_tools_is_refused(tab):
    _write(tab.record, CLOSING)
    assert _refused(_ask())
    assert tab.rolled == []


def test_the_same_prompt_once_a_turn_ended_after_it_starts_the_tab_again(tab):
    _write(tab.record, [*CLOSING, _wrote("見ました。 これは …", "14:42:00", stop="end_turn")])
    assert _ask().status_code == 202
    assert [sid for sid, _ in tab.rolled] == ["ses_a"]


def test_the_operator_s_close_now_that_began_the_turn_starts_the_tab_again(tab):
    _write(tab.record, [_wrote("済みました", "14:00:00", stop="end_turn"), _prompt("締めて", "14:30:00"),
                        _wrote("journal を書きます", "14:30:05"), _result("14:31:00")])
    assert _ask().status_code == 202


def test_the_operator_s_close_now_said_by_voice_while_the_tab_works_starts_the_tab_again(tab):
    """The voice stops the turn first (the interrupt ends it), and its words begin the next turn alone."""
    _write(tab.record, [_prompt("ビルドして", "14:20:00"), _wrote("ビルドします", "14:20:05"), _result("14:25:00"),
                        _prompt("[Request interrupted by user]", "14:40:00"), _prompt("[voice] 締めて", "14:40:01"),
                        _wrote("journal を書きます", "14:40:05"), _result("14:41:00")])
    assert _ask().status_code == 202


def test_words_typed_after_the_stop_button_begin_a_turn_and_start_the_tab_again(tab):
    _write(tab.record, [_prompt("ビルドして", "14:20:00"), _wrote("ビルドします", "14:20:05"),
                        {**_result("14:25:00"), "toolUseResult": "Error"},
                        _prompt("[Request interrupted by user for tool use]", "14:25:00"),
                        _prompt("締めて", "14:30:00"), _wrote("journal を書きます", "14:30:05")])
    assert _ask().status_code == 202


def test_voice_words_typed_after_the_ask_to_close_in_one_prompt_are_counted(tab):
    """The voice stops the turn, and Claude Code puts the queued ask back into the input; the words come after it. The
    prompt begins a turn (the interrupt ended the one before), and is counted all the same: its head is the ask."""
    _write(tab.record, [_prompt("ビルドして", "14:20:00"), _queued(CLOSE, "14:30:00"),
                        _prompt("[Request interrupted by user]", "14:40:00"),
                        _prompt(f"{CLOSE} [voice] 待って、先にこれ", "14:41:00"), _wrote("締めます", "14:41:05")])
    assert _refused(_ask())


def test_an_answer_to_a_ticket_is_counted(tab):
    _write(tab.record, [*CLOSING[:3], _queued(ticket_answer_envelope("home-261208-05", "B で"), "14:41:00"),
                        _wrote("起動し直しを打ちます", "14:41:05")])
    assert _refused(_ask())


@pytest.mark.parametrize("after", [
    _wrote("API Error: overloaded", "14:42:00", stop="stop_sequence", isApiErrorMessage=True),
    {**_wrote("No response requested.", "14:42:00", stop="stop_sequence"),
     "message": {"model": "<synthetic>", "stop_reason": "stop_sequence", "content": [{"type": "text", "text": "x"}]}},
    _wrote("sub-agent done", "14:42:00", stop="end_turn", isSidechain=True),
], ids=["api-error", "synthetic", "sub-agent"])
def test_rows_that_are_not_an_answer_do_not_end_the_turn(tab, after):
    _write(tab.record, [*CLOSING, after])
    assert _refused(_ask())


@pytest.mark.parametrize("rows", [
    [_queued(RELAYED, "14:41:00")],
    [_queued(f"{CLIENT_NOTICE_OPENING}\n<cache-warm n=\"1\" of=\"3\">\nwarm\n</cache-warm>", "14:41:00")],
    [_prompt("<bash-input>git status</bash-input>", "14:41:00"),
     _prompt("<bash-stdout>clean</bash-stdout><bash-stderr></bash-stderr>", "14:41:01")],
], ids=["another-tab", "client-notice", "bang-command"])
def test_after_the_end_of_a_turn_only_what_the_operator_did_not_say_starts_the_tab_again(tab, rows):
    _write(tab.record, [_prompt("ビルドして", "14:00:00"), _wrote("できました", "14:10:00", stop="end_turn"),
                        _prompt(CLOSE, "14:30:00"), _wrote("journal を書きます", "14:30:05"), *rows,
                        _wrote("起動し直しを打ちます", "14:41:05")])
    assert _ask().status_code == 202


def test_a_conversation_id_that_is_not_the_tab_s_record_is_not_counted_and_logged(tab, caplog):
    _write(tab.record, CLOSING)
    with caplog.at_level(logging.INFO, logger="backend.routes.rollover"):
        assert _ask("0b0b0b0b-0000-4000-8000-00000000000d").status_code == 202
    assert "the operator's prompts not counted" in caplog.text


# --- 届く途中の発話 ---------------------------------------------------------------------------------------------


def test_words_typed_while_a_tool_runs_are_on_their_way_until_the_record_shows_them(tab, monkeypatch, isolated_state):
    """The operator typed while `tabs rollover` ran: Claude Code queued it and writes it only when the tool returns."""
    _write(tab.record, [_prompt("ビルドして", "14:00:00"), _wrote("できました", "14:10:00", stop="end_turn"),
                        _prompt(CLOSE, "14:30:00"), _wrote("起動し直しを打ちます", "14:41:05")])
    isolated_state.stream_states["ses_a"] = StreamState(busy=True)

    async def queued_by_claude(session_id, payload, idempotency_key=None, **_):
        return {"ok": True, "confirmed": False}

    monkeypatch.setattr(terminal_routes, "pty_send", queued_by_claude)
    asyncio.run(terminal_routes.pty_send_from_person("ses_a", {"text": "待って", "enter": True}, None))
    assert _refused(_ask())
    assert tab.rolled == []


@pytest.mark.parametrize("sender, refused", [(None, True), ("ses_b", False)], ids=["operator", "another-tab"])
def test_a_message_held_for_the_launch_is_on_its_way_when_the_operator_sent_it(tab, monkeypatch, sender, refused):
    monkeypatch.setitem(first_message._held, "ses_a", [first_message._Held("待って", None, sender)])
    assert _refused(_ask()) is refused


@pytest.mark.parametrize("sender, refused", [(None, True), ("ses_b", False)], ids=["operator", "another-tab"])
def test_a_message_kept_at_a_window_is_on_its_way_when_the_operator_sent_it(tab, monkeypatch, sender, refused):
    monkeypatch.setattr(window_hold, "_loaded", True)
    monkeypatch.setitem(window_hold._kept, "ses_a", [window_hold.Kept("待って", None, sender, CONVERSATION, time.time())])
    assert _refused(_ask()) is refused


# --- 断った後 ---------------------------------------------------------------------------------------------------


def test_a_refused_tab_no_longer_holds_up_the_asks_to_the_other_tabs(tab, monkeypatch):
    monkeypatch.setitem(watch._held_from, str(tab.record), time.time())
    _write(tab.record, CLOSING)
    assert _refused(_ask())
    assert str(tab.record) not in watch._held_from


@pytest.fixture
def tokyo():
    before = os.environ.get("TZ")
    os.environ["TZ"] = "Asia/Tokyo"
    time.tzset()
    yield
    if before is None:
        os.environ.pop("TZ", None)
    else:
        os.environ["TZ"] = before
    time.tzset()


def test_the_refusal_says_how_many_and_the_last_time_in_this_machine_s_time(tab, tokyo):
    _write(tab.record, CLOSING)
    message = _ask().json()["detail"]["message"]
    assert message.startswith("操作者の発話にまだ答えていません (1 件、最後は 23:41)。締めを止めて、この会話で答えて turn を返してください。")
    assert "打ち直しでは直りません" in message and "引き継ぎ (言われた事と次の 1 手) を今に合わせて書き直し" in message


@pytest.mark.parametrize("pct, asked_again", [(55, True), (45, False)])
def test_the_refusal_promises_the_ask_again_only_past_the_line(tab, monkeypatch, pct, asked_again):
    monkeypatch.setattr(watch, "settings_for", lambda sid: {"working": {"context_pct": 50}})
    monkeypatch.setattr(watch, "context_pct_of", lambda sid: pct)
    _write(tab.record, CLOSING)
    message = _ask().json()["detail"]["message"]
    assert ("もう一度送ります" in message) is asked_again
    assert str(tab.record) in watch._refused


def test_the_operator_s_words_typed_after_the_202_go_into_the_envelope(tab, monkeypatch):
    """The words are read from the record right before the old claude is ended, not when the door answered."""
    order: list = []

    async def fake_restart(session_id, _=None):
        order.append("restart")
        return {"ok": True}

    async def fake_send(session_id, payload, idempotency_key=None, **_):
        order.append(payload["text"])
        return {"ok": True, "launched": True}

    import backend.routes.sessions as sessions      # read under the test's settings
    monkeypatch.setattr(sessions, "restart_session", fake_restart)
    monkeypatch.setattr(ro, "pty_send", fake_send)
    monkeypatch.setattr(ro, "ROLL_DELAY_SEC", 0)
    monkeypatch.setattr(ro, "jsonl_path_for_session", lambda sid: tab.record)
    envelope = functools.partial(ro.start_envelope, HANDOVER, None, None)    # as the door made it, with no words
    _write(tab.record, [_prompt("ビルドして", "14:00:00"), _wrote("できました", "14:10:00", stop="end_turn"),
                        _prompt(CLOSE, "14:30:00"), _queued("あと、明日は配備から", "14:41:30")])
    asyncio.run(REAL_ROLL("ses_a", envelope))
    assert order[0] == "restart" and "あと、明日は配備から\n</said>" in order[1] and "ビルドして" in order[1]


# --- 文 ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("child", [False, True], ids=["parent", "child"])
def test_the_ask_to_close_says_to_stop_closing_when_the_operator_talks(child):
    words = ro.close_envelope("ses_a", "context", 62, 0, child=child)
    assert OPERATOR_FIRST in words and GO_ON_AFTER in words


def test_the_notice_says_to_stop_closing_when_the_operator_talks_and_no_longer_either_way():
    words = ahead_envelope(42, 50)
    assert "then, unless the operator is talking to you, stop without waiting for a stopping point" in words
    assert OPERATOR_FIRST in words and "either way" not in words
