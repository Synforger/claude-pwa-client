"""Tests of the door that starts a tab again (`POST /sessions/{sid}/rollover`) against a `wait` nobody asked for: it
refuses with 409 `rollover_wait_not_asked` a `wait` chosen after the notice, and takes a `wait` after an ask to close or
in a turn the operator's words began. Also the reading of `mode=`, the child tabs, the turn a ticket's answer began
(the fix of the refusal while the operator waits) and the words of the notice.

Written against the door alone (its form and the record), so that the same file runs against the code before the
refusal existed, where every refusal here is answered 202. tmux and claude are not started: the record is a file in
tmp, and the restart is replaced (the `tab` fixture of `test_rollover_operator_waiting.py`).
"""
from __future__ import annotations

import logging

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend.rollover.rollover as watch
from backend._common.state import SessionDef
from backend.jsonl.jsonl_predicates import agent_envelope, AGENT_MESSAGE_OPENING
from backend.tests.ticket_answer_sample import ticket_answer_envelope
from backend.rollover.ahead_envelope import ahead_envelope
from backend.routes import rollover as ro
from backend.tests.rollover.test_rollover_operator_waiting import (  # noqa: F401 (= the fixture `tab`)
    CLOSE, CONVERSATION, _prompt, _queued, _result, _write, _wrote, tab,
)

NOTICE = ahead_envelope(43, 50)
WAIT = "tier=tiers/AP\nmode=wait\n"
CONTINUE = "tier=tiers/AP\nmode=continue\n"
# 12-09 の形: 操作者が頼んだ物を返した turn は終わり、 その後の知らせで開いた turn で自分から `wait` を打つ
ANSWERED = [_prompt("この文字起こしを読んで要点を返して", "15:30:00"), _wrote("読みます", "15:30:05"), _result("15:31:00"),
            _wrote("要点はこうです …", "15:36:00", stop="end_turn")]


def _ask(text: str = WAIT, conversation: str | None = CONVERSATION):
    app = FastAPI()
    app.include_router(ro.router)
    form = {"text": text, **({"conversation": conversation} if conversation is not None else {})}
    with TestClient(app) as client:
        return client.post("/sessions/ses_a/rollover", data=form)


def _refused(response) -> bool:
    return response.status_code == 409 and response.json()["detail"]["code"] == "rollover_wait_not_asked"


# --- 断る -------------------------------------------------------------------------------------------------------


def test_a_wait_in_the_turn_the_notice_began_is_refused_and_starts_nothing(tab):
    _write(tab.record, [*ANSWERED, _prompt(NOTICE, "15:38:00"), _wrote("区切りなので締めます", "15:38:05"),
                        _result("15:39:00")])
    response = _ask()
    assert _refused(response)
    assert tab.rolled == []
    message = response.json()["detail"]["message"]
    assert message.startswith("知らせの後に自分から締める時、操作者に頼まれた物を返してから操作者が受けるまでの間と、")
    assert "`wait` で締めるのは、締めの頼みが届いた後か、操作者が締めてよいと言った turn です。" in message
    assert "continue" not in message


def test_a_wait_in_the_turn_the_operator_began_is_refused_once_the_notice_came_into_it(tab):
    _write(tab.record, [_prompt("この文字起こしを読んで要点を返して", "15:30:00"), _wrote("読みます", "15:30:05"),
                        _queued(NOTICE, "15:34:00"), _result("15:35:00"), _wrote("要点を返して締めます", "15:36:00")])
    assert _refused(_ask())


def test_an_ask_to_close_quoted_in_another_tab_s_message_does_not_let_a_wait_through(tab):
    quoted = agent_envelope(AGENT_MESSAGE_OPENING, "クライアントアプリ", "ses_b", f"この頼みの形です:\n{CLOSE}")
    _write(tab.record, [_prompt(quoted, "15:30:00"), _wrote("読みました", "15:31:00", stop="end_turn"),
                        _prompt(NOTICE, "15:38:00"), _wrote("締めます", "15:38:05")])
    assert _refused(_ask())


@pytest.mark.parametrize("opening", [
    agent_envelope(AGENT_MESSAGE_OPENING, "normal", "ses_b", "締めて"),
    ro.start_envelope("tier=tiers/AP\nmode=continue"),
], ids=["another-tab", "start"])
def test_a_wait_in_a_turn_not_begun_by_the_operator_is_refused(tab, opening):
    _write(tab.record, [*ANSWERED, _prompt(opening, "15:38:00"), _wrote("締めます", "15:38:05")])
    assert _refused(_ask())


def test_a_wait_sent_to_the_door_itself_is_judged_by_the_last_mode_line_of_its_text(tab):
    _write(tab.record, [*ANSWERED, _prompt(NOTICE, "15:38:00"), _wrote("締めます", "15:38:05")])
    assert _refused(_ask("次は配備から\nmode=continue\n…\nmode=wait"))
    assert _ask("mode=wait\n次は配備から\nmode=continue").status_code == 202


# --- 通す -------------------------------------------------------------------------------------------------------


def test_a_wait_after_the_ask_to_close_starts_the_tab_again(tab):
    _write(tab.record, [*ANSWERED, _prompt(CLOSE, "15:40:00"), _wrote("締めます", "15:40:05"), _result("15:41:00")])
    assert _ask().status_code == 202
    assert [sid for sid, _ in tab.rolled] == ["ses_a"]


def test_a_wait_after_the_ask_to_close_and_a_talk_with_the_operator_starts_the_tab_again(tab):
    _write(tab.record, [_prompt(NOTICE, "15:20:00"), _wrote("続けます", "15:20:05", stop="end_turn"),
                        _prompt(CLOSE, "15:40:00"), _wrote("締めます", "15:40:05"),
                        _queued("待って、これだけ見て", "15:41:00"), _wrote("見ました", "15:42:00", stop="end_turn"),
                        _prompt(NOTICE.replace("43", "48"), "15:45:00"), _wrote("締め直します", "15:45:05")])
    assert _ask().status_code == 202


def test_a_wait_in_the_turn_the_operator_s_restart_now_began_starts_the_tab_again(tab):
    _write(tab.record, [*ANSWERED, _prompt(NOTICE, "15:38:00"), _wrote("続けます", "15:38:05", stop="end_turn"),
                        _prompt("起動し直していいよ", "15:50:00"), _wrote("締めます", "15:50:05"), _result("15:51:00")])
    assert _ask().status_code == 202


def test_a_wait_while_an_ask_to_close_typed_by_the_watch_has_not_reached_the_record_starts_the_tab_again(
        tab, monkeypatch):
    _write(tab.record, [*ANSWERED, _prompt(NOTICE, "15:38:00"), _wrote("締めます", "15:38:05")])
    monkeypatch.setitem(watch._pending, str(tab.record), 1)
    assert _ask().status_code == 202


def test_a_child_tab_s_wait_in_the_turn_the_notice_began_starts_the_tab_again(tab, isolated_state):
    isolated_state.sessions_meta["ses_a"] = SessionDef(id="ses_a", agent_id="agent_a", title="work", created_at=0,
                                                       child=True, parent_id="ses_p")
    _write(tab.record, [*ANSWERED, _prompt(NOTICE, "15:38:00"), _wrote("締めます", "15:38:05")])
    assert _ask().status_code == 202


@pytest.mark.parametrize("text", [CONTINUE, "tier=tiers/AP\n次は配備から"], ids=["continue", "no-mode"])
def test_a_text_that_does_not_say_wait_is_not_judged(tab, text):
    _write(tab.record, [*ANSWERED, _prompt(NOTICE, "15:38:00"), _wrote("締めます", "15:38:05")])
    assert _ask(text).status_code == 202


def test_a_conversation_id_that_is_not_the_tab_s_record_is_not_judged_and_logged(tab, caplog):
    _write(tab.record, [*ANSWERED, _prompt(NOTICE, "15:38:00"), _wrote("締めます", "15:38:05")])
    with caplog.at_level(logging.INFO, logger="backend.routes.rollover"):
        assert _ask(conversation="0b0b0b0b-0000-4000-8000-00000000000d").status_code == 202
    assert "the wait not judged" in caplog.text


# --- 票の答えで開いた turn (= 操作者が待っている間の断りの直し) ------------------------------------------------------------


@pytest.mark.parametrize("text", [CONTINUE, WAIT], ids=["continue", "wait"])
def test_the_turn_one_answer_to_a_ticket_began_starts_the_tab_again(tab, text):
    _write(tab.record, [*ANSWERED, _prompt(ticket_answer_envelope("home-261209-02", "締めてよい"), "15:50:00"),
                        _wrote("締めます", "15:50:05"), _result("15:51:00")])
    assert _ask(text).status_code == 202


def test_words_after_an_answer_to_a_ticket_that_began_the_turn_are_still_waited_on(tab):
    answer = ticket_answer_envelope("home-261209-02", "締めてよい")
    _write(tab.record, [*ANSWERED, _prompt(f"{answer}\n[voice] 待って、先にこれ", "15:50:00"),
                        _wrote("締めます", "15:50:05")])
    assert _ask(CONTINUE).json()["detail"]["code"] == "rollover_operator_waiting"


# --- 知らせの文 -------------------------------------------------------------------------------------------------


def test_the_notice_says_who_a_stopping_point_waits_on_and_what_wait_is_for():
    words = ahead_envelope(42, 50)
    assert "Do what the operator asks of you; new work from another tab goes to the next session." in words
    assert ("waiting on a check or on another tab's answer or landing is a stopping point too; the time from handing "
            "back what the operator asked for until the operator answers it, and waiting on the operator's answer, "
            "are not") in words.replace("Waiting on a check", "waiting on a check")
    assert "If you are already at a stopping point and nothing is asked of you, close now." in words
    assert "`wait` is for a close after the ask to close comes or when the operator says to close" in words
    for gone in ("take no new work", "waiting on something is a stopping point too", "If you are not at work"):
        assert gone not in words
