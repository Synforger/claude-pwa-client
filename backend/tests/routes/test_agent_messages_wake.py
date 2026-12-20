"""A message to a tab whose claude it had to start: typed only once the screen is Claude's, and only said to have
arrived when the tab took it (`routes/agent_messages.py`, `terminal/receipt.py`)."""
from __future__ import annotations

import pytest

import backend.routes.agent_messages as am
from backend.terminal.receipt import Taken
from backend.tests.routes.test_agent_messages import (  # noqa: F401  (= fixtures of the tests of the same door)
    _send, client, keys, no_tmux, started, tabs, typed,
)


def _taken(stage: am.Stage = am.Stage.DELIVERED, result: dict | None = None) -> Taken:
    return Taken(stage, {"ok": True, "confirmed": True} if result is None else result)


def _code(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def test_a_started_claude_is_typed_to_only_once_its_screen_is_claudes(client, tabs, typed, started, no_tmux, monkeypatch):
    looked_when_typed: list[int] = []

    async def screen(session_id):
        looked_when_typed.append(len(typed))
        return True
    monkeypatch.setattr(am, "wait_for_claude_screen", screen)
    monkeypatch.setattr(am.input_ready, "wait_ready", _ready)
    monkeypatch.setattr(am.input_ready, "launching", lambda session_id: True)    # what the start typed leaves behind
    assert _send(client, to="ses_idle").status_code == 200
    assert looked_when_typed == [0] and len(typed) == 1               # the look came before anything was typed


@pytest.fixture
def screen_looks(monkeypatch) -> list[str]:
    """The tabs whose pane was looked at for Claude's screen."""
    looked: list[str] = []

    async def screen(session_id):
        looked.append(session_id)
        return True
    monkeypatch.setattr(am, "wait_for_claude_screen", screen)
    return looked


def test_a_new_conversation_is_not_waited_for_a_screen_that_the_pane_does_not_have(client, tabs, typed, started,
                                                                                    screen_looks, monkeypatch):
    # The pane holds a shell and nothing is started: the message's own typing starts the claude, so a wait for Claude's
    # screen would only run out its 20 seconds.
    monkeypatch.setattr(am, "uses_launcher", lambda sid: True)
    assert _send(client, to="ses_idle").status_code == 200
    assert screen_looks == [] and typed[0][0] == "ses_idle"


def test_a_new_conversation_is_still_checked_for_receipt(client, tabs, typed, started, screen_looks, monkeypatch):
    monkeypatch.setattr(am, "uses_launcher", lambda sid: True)
    delivered: list[str] = []

    async def taken(session_id, text, **_):
        delivered.append(session_id)
        return _taken()
    monkeypatch.setattr(am, "deliver_to_woken", taken)
    assert _send(client, to="ses_idle").status_code == 200
    assert delivered == ["ses_idle"]


def test_a_reopened_conversation_is_waited_for_its_screen(client, tabs, typed, started, keys, screen_looks, monkeypatch):
    monkeypatch.setattr(am, "uses_launcher", lambda sid: False)
    monkeypatch.setattr(am, "resume_command_for", lambda sid: "main --resume abc")
    try:
        assert _send(client, to="ses_idle").status_code == 200
    finally:
        am.input_ready.forget("ses_idle")
    assert screen_looks == ["ses_idle"]


def test_a_start_the_screen_made_is_waited_for_its_screen(client, tabs, typed, started, no_tmux, screen_looks, monkeypatch):
    monkeypatch.setattr(am.input_ready, "wait_ready", _ready)
    monkeypatch.setattr(am.input_ready, "launching", lambda session_id: True)
    assert _send(client, to="ses_idle").status_code == 200
    assert screen_looks == ["ses_idle"]


def test_a_screen_that_is_never_recognised_is_typed_to_and_checked_for_receipt(client, tabs, typed, started, no_tmux,
                                                                               monkeypatch):
    # an installation without Claude's status bar never shows the screen the wait looks for
    async def never(session_id):
        return False
    delivered: list[str] = []

    async def taken(session_id, text, **_):
        delivered.append(session_id)
        return _taken()
    monkeypatch.setattr(am, "wait_for_claude_screen", never)
    monkeypatch.setattr(am, "deliver_to_woken", taken)
    monkeypatch.setattr(am.input_ready, "wait_ready", _ready)
    r = _send(client, to="ses_idle")
    assert r.status_code == 200 and delivered == ["ses_idle"]


def test_a_message_the_woken_tab_did_not_take_is_refused_not_said_to_have_arrived(
        client, tabs, typed, started, no_tmux, monkeypatch):
    async def not_taken(session_id, text, **_):
        return _taken(am.Stage.MAYBE_TYPED)
    monkeypatch.setattr(am, "deliver_to_woken", not_taken)
    monkeypatch.setattr(am.input_ready, "wait_ready", _ready)
    r = _send(client, to="ses_idle")
    assert _code(r) == (500, "agent_message_unconfirmed")
    assert "届いているかもしれません" in r.json()["detail"]["message"]


def test_a_tab_that_was_running_is_checked_for_receipt_like_a_started_one(client, tabs, typed, monkeypatch):
    checked: list[str] = []

    async def type_and_confirm(session_id, text, **_):
        checked.append(session_id)
        return _taken()

    async def must_not_be_asked(*_a, **_):
        raise AssertionError("a running tab is not waited for a screen or a launch")
    monkeypatch.setattr(am, "type_and_confirm", type_and_confirm)
    monkeypatch.setattr(am, "wait_for_claude_screen", must_not_be_asked)
    monkeypatch.setattr(am, "deliver_to_woken", must_not_be_asked)
    r = _send(client)
    assert r.status_code == 200 and r.json()["ok"] is True and checked == ["ses_receiver"]


def test_the_message_of_the_clients_own_features_goes_through_the_same_door(tabs, typed, started, no_tmux, monkeypatch):
    from backend.accounts.client_message import send_to_tab  # noqa: PLC0415
    from backend.tests.async_run import run  # noqa: PLC0415
    from backend.terminal.receipt import Stage  # noqa: PLC0415
    monkeypatch.setattr(am.input_ready, "wait_ready", _ready)
    assert run(send_to_tab("ses_idle", "carry on")) is Stage.DELIVERED                   # woken: delivered and checked
    assert typed[-1] == ("ses_idle", {"text": "carry on", "enter": True})

    async def not_taken(session_id, text, **_):
        return _taken(am.Stage.MAYBE_TYPED)
    monkeypatch.setattr(am, "deliver_to_woken", not_taken)
    assert run(send_to_tab("ses_idle", "carry on")) is Stage.MAYBE_TYPED                # a row that did not show is not a delivery


async def _ready(session_id, timeout=None):
    return True


# --- the stage a delivery got to (`deliver_staged`) ---

def _staged(woke: bool, monkeypatch, *, pty=None, woken=None):
    from backend.tests.async_run import run  # noqa: PLC0415

    async def answer(*_args, **_kwargs):
        if isinstance(woken, BaseException):
            raise woken
        return woken
    monkeypatch.setattr(am, "type_and_confirm", answer)
    monkeypatch.setattr(am, "deliver_to_woken", answer)
    return run(am.deliver_staged("ses_idle", "hello", woke))


@pytest.mark.parametrize("woke", [False, True])
@pytest.mark.parametrize("answer, stage, code", [
    (_taken(), am.Stage.DELIVERED, None),
    (_taken(am.Stage.DELIVERED, {"ok": True, "held": "window"}), am.Stage.DELIVERED, None),
    (_taken(am.Stage.MAYBE_TYPED, {"ok": True, "confirmed": False}), am.Stage.MAYBE_TYPED, am.UNCONFIRMED_CODE),
    (_taken(am.Stage.NOT_TYPED, {"ok": True, "confirmed": False}), am.Stage.NOT_TYPED, "agent_message_receiver_not_ready"),
    (_taken(am.Stage.NOT_TYPED, {"ok": False, "reason": "not_ready"}), am.Stage.NOT_TYPED,
     "agent_message_receiver_not_ready"),
    (_taken(am.Stage.NOT_TYPED, {"ok": False, "reason": "window_open"}), am.Stage.NOT_TYPED,
     "agent_message_receiver_not_ready"),
    (_taken(am.Stage.MAYBE_TYPED, {"ok": False}), am.Stage.MAYBE_TYPED, am.UNCONFIRMED_CODE),
])
def test_a_tab_is_told_by_what_the_receipt_says_whether_it_was_running_or_started(monkeypatch, woke, answer, stage, code):
    delivery = _staged(woke, monkeypatch, woken=answer)
    assert delivery.stage is stage and (delivery.error[1] if delivery.error else None) == code


def test_what_the_typing_added_for_the_check_is_not_given_to_the_sender(monkeypatch):
    delivery = _staged(False, monkeypatch, woken=_taken(am.Stage.DELIVERED, {"ok": True, "confirmed": True, "pos": 9, "record": "r"}))
    assert delivery.result == {"ok": True, "confirmed": True}


def test_a_stop_of_the_backend_before_the_typing_typed_nothing_and_one_after_it_may_have(monkeypatch):
    from backend._internal.stop_signal import BackendStopping  # noqa: PLC0415
    before = _staged(True, monkeypatch, woken=am.StoppedBeforeTyping())
    after = _staged(True, monkeypatch, woken=BackendStopping())
    assert (before.stage, after.stage) == (am.Stage.NOT_TYPED, am.Stage.MAYBE_TYPED)
    assert isinstance(before.stop, am.StoppedBeforeTyping) and isinstance(after.stop, BackendStopping)


def test_the_door_still_refuses_with_the_codes_it_always_had(monkeypatch):
    from fastapi import HTTPException  # noqa: PLC0415
    from backend.tests.async_run import run  # noqa: PLC0415
    _staged(True, monkeypatch, woken=_taken(am.Stage.MAYBE_TYPED, {"ok": True, "confirmed": False}))
    with pytest.raises(HTTPException) as error:
        run(am.deliver_message("ses_idle", "hello", True))
    assert error.value.detail["code"] == "agent_message_unconfirmed"
