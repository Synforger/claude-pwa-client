"""An ask that is refused leaves the reason in the log (`ask: refused session=… code=… reason=…`), and the reason of a busy
tab comes from the same place as the judgement itself (`routes/overview.py` `busy_reason`, `is_busy`)."""
from __future__ import annotations

import itertools
import logging

import pytest
from fastapi import HTTPException

import backend._common.state as state_mod
from backend.ask import ask_turn, turn_waiters
from backend.routes.overview import busy_reason, is_busy
from backend.tests.ask.conftest import TAB
from backend.tests.async_run import run


@pytest.fixture(autouse=True)
def running(monkeypatch):
    monkeypatch.setattr(turn_waiters, "_stopping", False)


def _refused(coroutine, caplog) -> str:
    """The code the ask is refused with, and the one line of the log that says why."""
    caplog.set_level(logging.INFO)
    with pytest.raises(HTTPException) as caught:
        run(coroutine)
    code = caught.value.detail["code"]
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("ask: refused")]
    assert len(lines) == 1 and lines[0].startswith(f"ask: refused session={TAB} code={code} reason=")
    return lines[0].split("reason=", 1)[1]


def test_a_busy_tab_is_refused_with_what_made_it_busy(head, monkeypatch, caplog):
    monkeypatch.setattr(ask_turn, "busy_reason", lambda session_id: "pane_working,busy,queued_sends=1")
    assert _refused(ask_turn.ask(TAB, "hello"), caplog) == "pane_working,busy,queued_sends=1"
    assert head.typed == []


def test_an_ask_that_comes_while_another_waits_is_refused_with_the_time_the_other_was_typed(head, caplog):
    waiter = turn_waiters.start_waiting(TAB)
    assert _refused(ask_turn.ask(TAB, "hello"), caplog) == "another_ask_waits(typed_at=not_typed_yet)"
    caplog.clear()
    waiter.typed_at = 1_700_000_000.0
    reason = _refused(ask_turn.ask(TAB, "hello"), caplog)
    assert reason.startswith("another_ask_waits(typed_at=20") and "not_typed_yet" not in reason


def test_a_delivery_that_cannot_take_the_text_is_refused_with_its_cause(head, caplog):
    head.delivery_error = (409, "agent_message_receiver_not_ready", "no")
    assert _refused(ask_turn.ask(TAB, "hello"), caplog) == "agent_message_receiver_not_ready"


def test_a_backend_that_stops_refuses_with_the_reason_of_the_stop(head, caplog):
    turn_waiters.end_waits()
    assert _refused(ask_turn.ask(TAB, "hello"), caplog) == ask_turn.STOP_REASON


def test_a_conversation_that_does_not_open_is_refused_with_that_reason(head, monkeypatch, caplog):
    head.opens = False
    monkeypatch.setattr(ask_turn, "CLEAR_WAIT_SEC", 0.02)
    assert _refused(ask_turn.ask(TAB, "hello", fresh=True), caplog) == "conversation_not_opened"


def test_a_refusal_the_asker_can_do_nothing_about_is_not_logged_as_one(head, caplog):
    head.config = {"launch_alias": "worker"}                    # `ask_not_allowed`: a tab that takes no asks
    caplog.set_level(logging.INFO)
    with pytest.raises(HTTPException):
        run(ask_turn.ask(TAB, "hello"))
    assert not [r for r in caplog.records if r.getMessage().startswith("ask: refused")]


@pytest.mark.parametrize(("busy", "pane", "queued", "stopped", "reason"), [
    (False, False, 0, False, None),
    (False, True, 0, False, "pane_working"),
    (True, False, 0, False, "busy"),
    (True, True, 0, False, "pane_working,busy"),
    (True, False, 2, False, "busy,queued_sends=2"),
    (False, False, 2, False, None),                              # a queue alone does not make the tab work
    (True, True, 2, True, None),                                 # the operator's stop wins over all of them
])
def test_the_words_of_the_reason_are_what_the_judgement_saw(isolated_state, busy, pane, queued, stopped, reason):
    isolated_state.stream_states[TAB] = state_mod.StreamState(busy=busy, pane_working=pane, queued_sends=queued,
                                                              user_stopped=stopped)
    assert busy_reason(TAB) == reason and is_busy(TAB) is (reason is not None)


def test_a_tab_with_no_state_is_not_busy_and_has_no_reason(isolated_state):
    assert busy_reason("ses_none") is None and is_busy("ses_none") is False


def test_the_judgement_and_its_reason_agree_on_every_combination(isolated_state):
    for busy, pane, queued, stopped in itertools.product([False, True], [False, True], [0, 3], [False, True]):
        isolated_state.stream_states[TAB] = state_mod.StreamState(busy=busy, pane_working=pane, queued_sends=queued,
                                                                  user_stopped=stopped)
        assert is_busy(TAB) is (busy_reason(TAB) is not None) is (not stopped and (busy or pane))
