"""A message that opens a tab again (`agent_messages.wake_tab`) puts the tab on the account it may run on first, once,
outside the locks of the openers, and does not type a second opening after the move did. A tab that was to be moved and was
not (a sleeping one too) is not opened: the message is refused with `agent_message_receiver_not_ready`, and the one the
account hold kept for it stays kept.

No tmux and no claude run: the registered hook, the look at the pane and the typing are replaced.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import backend.terminal.input_ready as input_ready
import backend.terminal.pane_order as pane_order
import backend.terminal.session_resolver as resolver
from backend._common.state import SessionDef, SleepMark
from backend.routes import agent_messages as am
from backend.tests.async_run import run

SID = "ses_shell"
COMMAND = "main --resume OLD"


@pytest.fixture
def opening(monkeypatch, isolated_state) -> SimpleNamespace:
    """`seen.tmux` says whether a shell is left in the pane, `seen.answer` what the hook answers, `seen.moves` whether it moves
    the tab (types the reopening, which starts it: `seen.reopened`); `seen.keys` is what was typed into the shell
    and `seen.started` how many times the terminal's start was asked for."""
    seen = SimpleNamespace(asked=[], under_spawn_lock=[], deciding=[], started=0, keys=[], reopened=0, answer=True,
                           moves=False, tmux=True)
    isolated_state.sessions_meta[SID] = SessionDef(id=SID, agent_id="agent_a", title="shell", created_at=0,
                                                 child=True)   # a child keeps its task: its shell gets the conversation back

    async def hook(session_id):
        seen.asked.append(session_id)
        seen.under_spawn_lock.append(resolver.spawn_lock(session_id).locked())
        seen.deciding.append(pane_order.is_deciding_launch(session_id))
        if seen.moves:
            seen.reopened += 1
            input_ready.mark_starting(session_id)
        return seen.answer

    async def ensure(_sid):
        seen.started += 1

    async def ready(_sid, _timeout=None):
        return True

    async def screen(_sid):
        return True

    async def register(_sid, max_wait):
        return None

    monkeypatch.setattr(resolver, "_wake_hook", hook)
    monkeypatch.setattr(resolver, "resume_command_for", lambda _sid: COMMAND)
    monkeypatch.setattr(resolver, "has_tmux_session", lambda _sid: seen.tmux)
    monkeypatch.setattr(resolver, "_spawn_locks", {})
    monkeypatch.setattr(am, "resume_command_for", lambda _sid: COMMAND)
    monkeypatch.setattr(am, "has_tmux_session", lambda _sid: seen.tmux)
    monkeypatch.setattr(am, "uses_launcher", lambda _sid: True)
    monkeypatch.setattr(am, "_tab_running", lambda _sid: False)
    monkeypatch.setattr(am, "claude_in_pane", lambda _sid: False)
    monkeypatch.setattr(am, "ensure_pty_session_for", ensure)
    monkeypatch.setattr(am, "wait_for_claude_screen", screen)
    monkeypatch.setattr(am, "register_claude_when_ready", register)
    monkeypatch.setattr(am, "tmux_send_keys", lambda session_id, text=None, key=None, enter=False:
                        seen.keys.append((session_id, key or text)) or True)
    monkeypatch.setattr(input_ready, "wait_ready", ready)
    yield seen
    input_ready.forget(SID)


def _wake() -> bool:
    return run(am.wake_tab(SID))


def _refused_with(code: str) -> None:
    with pytest.raises(HTTPException) as error:
        _wake()
    assert (error.value.status_code, error.value.detail["code"]) == (409, code)


@pytest.mark.parametrize("shell_left", [True, False], ids=["a shell is left in the pane", "no terminal"])
def test_a_tab_that_is_moved_is_asked_once_outside_the_locks_and_is_reopened_once_by_the_move(opening, shell_left):
    opening.tmux, opening.moves = shell_left, True
    assert _wake() is True
    assert opening.asked == [SID] and opening.under_spawn_lock == [False] and opening.deciding == [False]
    assert opening.reopened == 1 and opening.keys == []                # the message did not type another opening


def test_a_shell_left_alone_by_a_tab_that_stays_is_reopened_by_the_message_once(opening):
    assert _wake() is True
    assert opening.asked == [SID] and opening.keys == [(SID, "C-u"), (SID, COMMAND)]


def test_a_tab_that_was_to_be_moved_and_was_not_is_not_opened_and_the_message_is_refused(opening):
    opening.answer = False
    _refused_with("agent_message_receiver_not_ready")
    assert opening.started == 0 and opening.keys == []


def test_a_sleeping_tab_that_could_not_be_moved_is_not_opened_either(opening, isolated_state):
    isolated_state.sessions_meta[SID].sleep = SleepMark(claude_sid="OLD", record="/record.jsonl", slept_at=1)
    opening.answer = False
    _refused_with("agent_message_receiver_not_ready")
    assert opening.started == 0 and opening.keys == []


def test_a_message_the_tab_refused_leaves_the_kept_message_kept(opening, isolated_state, monkeypatch):
    # the hold hands a kept message over by sending it to the tab (`send_to_tab`): the refusal is a send that did not take
    import backend.account_hold.hold_resume as hold_resume  # noqa: PLC0415
    meta = isolated_state.sessions_meta[SID]
    meta.kept_messages = ["first", "second"]
    opening.answer = False

    async def send(session_id, text):
        try:
            await am.wake_tab(session_id)
        except HTTPException:
            return False
        return True
    monkeypatch.setattr(hold_resume, "send_to_tab", send)
    monkeypatch.setattr(hold_resume, "has_no_claude", lambda _sid: True)
    monkeypatch.setattr(hold_resume, "clear_account_for", lambda *_args, **_options: "personal")
    assert run(hold_resume._hand_over(SID, [], {}, 0.0)) == 0
    assert meta.kept_messages == ["first", "second"]


def test_a_tab_with_no_conversation_is_not_asked_by_the_message(opening, monkeypatch):
    monkeypatch.setattr(resolver, "resume_command_for", lambda _sid: None)
    monkeypatch.setattr(am, "resume_command_for", lambda _sid: None)
    run(am.wake_tab(SID))
    assert opening.asked == []
