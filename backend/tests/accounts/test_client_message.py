"""The client's own messages to tabs (`backend/accounts/client_message.py`) are typed into the tabs agents work in,
and never into a tab set up for a program to ask (the program asks again itself) nor into a tab that sleeps with no
account clear to run on (the gate answers `Stage.GATED` and starts nothing)."""
from __future__ import annotations

import pytest

from backend._internal.stop_signal import BackendStopping
from backend.account_hold import hold_mail
from backend.accounts import client_message
from backend.routes.agent_messages import Delivery
from backend.terminal.receipt import Stage
from backend.tests.async_run import run


@pytest.fixture
def tabs(monkeypatch):
    """Two tabs, one set up for asks; what was typed into which, and which were woken."""
    seen = {"woken": [], "typed": []}

    async def wake(session_id: str) -> bool:
        seen["woken"].append(session_id)
        return False

    async def deliver(session_id: str, text: str, woke: bool, **_kwargs) -> Delivery:
        seen["typed"].append((session_id, text))
        return Delivery(Stage.DELIVERED, {"ok": True})

    closed = {"ses_sleeper"}
    monkeypatch.setattr(hold_mail, "no_account_clear", lambda session_id: session_id in closed)
    monkeypatch.setattr(client_message, "takes_asks", lambda session_id: session_id == "ses_asked")
    monkeypatch.setattr(client_message, "wake_tab", wake)
    monkeypatch.setattr(client_message, "deliver_staged", deliver)
    return seen


def test_a_working_tab_is_woken_and_typed_into(tabs):
    assert run(client_message.send_to_tab("ses_worker", "carry on")) is Stage.DELIVERED
    assert tabs == {"woken": ["ses_worker"], "typed": [("ses_worker", "carry on")]}


def test_a_kept_message_is_typed_so_that_a_window_keeps_it_for_its_sender(tabs, monkeypatch):
    seen = {}

    async def deliver(session_id, text, woke, **kwargs):
        seen.update(kwargs)
        return Delivery(Stage.DELIVERED, {"ok": True, "held": "window"})
    monkeypatch.setattr(client_message, "deliver_staged", deliver)
    assert run(client_message.send_to_tab("ses_worker", "hello", hold=True, sender="ses_sender")) is Stage.DELIVERED
    assert seen == {"hold": True, "sender": "ses_sender"}


def test_a_tab_set_up_for_asks_is_neither_woken_nor_typed_into_and_counts_as_told(tabs):
    assert run(client_message.send_to_tab("ses_asked", "carry on")) is Stage.DELIVERED
    assert tabs == {"woken": [], "typed": []}


def test_a_tab_that_is_not_waited_for_because_the_backend_stops_is_not_told(tabs, monkeypatch):
    async def wake(session_id: str) -> bool:
        raise BackendStopping
    monkeypatch.setattr(client_message, "wake_tab", wake)
    assert run(client_message.send_to_tab("ses_worker", "carry on")) is Stage.NOT_TYPED
    assert tabs["typed"] == []


def test_a_sleeping_tab_with_no_account_clear_is_neither_woken_nor_typed_into_and_the_gate_says_so(tabs, caplog):
    caplog.set_level("INFO", logger=client_message.logger.name)
    stage = run(client_message.send_to_tab("ses_sleeper", "carry on"))
    assert stage is Stage.GATED and not stage
    assert tabs == {"woken": [], "typed": []}
    assert "client message: no account is clear; not sent session=ses_sleeper" in caplog.text


def test_only_a_delivered_message_reads_as_true(tabs):
    assert [bool(stage) for stage in Stage] == [True, False, False, False]


@pytest.mark.parametrize("stage", [Stage.NOT_TYPED, Stage.MAYBE_TYPED])
def test_the_stage_the_delivery_answers_is_the_stage_the_caller_gets(tabs, monkeypatch, stage):
    async def deliver(session_id, text, woke, **_kwargs):
        return Delivery(stage, error=(409, "agent_message_not_taken", "not taken"))
    monkeypatch.setattr(client_message, "deliver_staged", deliver)
    assert run(client_message.send_to_tab("ses_worker", "carry on")) is stage


def test_a_tab_that_could_not_be_started_got_nothing_and_a_typing_that_raised_may_have_got_it(tabs, monkeypatch):
    from fastapi import HTTPException

    async def wake(session_id):
        raise HTTPException(409, {"code": "agent_message_receiver_not_ready", "message": "not started"})
    monkeypatch.setattr(client_message, "wake_tab", wake)
    assert run(client_message.send_to_tab("ses_worker", "carry on")) is Stage.NOT_TYPED

    async def wake_fine(session_id):
        return False

    async def raising(session_id, text, woke, **_kwargs):
        raise HTTPException(500, {"code": "x", "message": "pty"})
    monkeypatch.setattr(client_message, "wake_tab", wake_fine)
    monkeypatch.setattr(client_message, "deliver_staged", raising)
    assert run(client_message.send_to_tab("ses_worker", "carry on")) is Stage.MAYBE_TYPED
