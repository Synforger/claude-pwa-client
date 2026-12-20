"""The doors of the terminal that open a tab again ask what is registered (`session_resolver.register_wake_hook`) to put the
tab on the account it may run on first, outside the locks of the openers (the spawn lock, `deciding_launch`), since the
move reopens the tab itself: the terminal's own start (`ensure_pty_session_for`) and the screen's terminal
(`/ws/pty/{sid}`) ask for a tab with no terminal that has a conversation to reopen, never for a shell left alone; the first
message (`launch_with_first_message`) asks for a shell too, and does not type a second opening after the move did.

No tmux and no claude run: the look, the spawn and the typing are replaced; `seen.asked` is what the hook was asked.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

import backend.terminal.first_message as first_message
import backend.terminal.input_ready as input_ready
import backend.terminal.pane_order as pane_order
import backend.terminal.routes as routes
import backend.terminal.session_resolver as resolver
from backend._common.state import SessionDef, SleepMark
from backend.tests.async_run import run
from backend.terminal.runner import pty_sessions

SID = "ses_reopening"


class _Socket:
    async def accept(self) -> None:
        return None

    async def send_text(self, _text: str) -> None:
        return None

    async def close(self, code: int = 1000, reason: str = "") -> None:
        return None


@pytest.fixture
def doors(monkeypatch, isolated_state) -> SimpleNamespace:
    """`seen.tmux` says whether the tab's terminal exists (a shell left in it), `seen.conversation` whether there is a
    conversation to reopen, `seen.answer` what the hook answers, `seen.moves` whether it moves the tab (= types the
    reopening: `seen.reopened`)."""
    seen = SimpleNamespace(asked=[], under_spawn_lock=[], deciding=[], order=[], spawned=[], reopened=0, typed=[],
                           answer=True, moves=False, tmux=False, conversation=True)
    isolated_state.sessions_meta[SID] = SessionDef(id=SID, agent_id="agent_a", title="reopening", created_at=0)

    async def spawn(session_id, **_options):
        seen.spawned.append(session_id)
        return SimpleNamespace(exit_event=asyncio.Event())

    async def hook(session_id):
        seen.order.append("hook")
        seen.asked.append(session_id)
        seen.under_spawn_lock.append(resolver.spawn_lock(session_id).locked())
        seen.deciding.append(pane_order.is_deciding_launch(session_id))
        if seen.moves:
            seen.reopened += 1
            input_ready.mark_starting(session_id)
        return seen.answer

    for module in (routes, resolver):
        monkeypatch.setattr(module, "spawn_pty_session", spawn)
        monkeypatch.setattr(module, "has_tmux_session", lambda _sid: seen.tmux)
    monkeypatch.setattr(routes, "_resolve_agent_cfg", lambda _sid: {})
    monkeypatch.setattr(routes, "_resolve_launch_alias", lambda _sid: None)
    monkeypatch.setattr(routes, "_resolve_autoresume_fallback", lambda _sid: None)
    monkeypatch.setattr(resolver, "resolve_agent_cfg", lambda _sid: {})
    monkeypatch.setattr(resolver, "resolve_extra_env", lambda *_args: {})
    monkeypatch.setattr(resolver, "resolve_launch_alias", lambda *_args, **_options: None)
    monkeypatch.setattr(resolver, "resolve_autoresume_fallback", lambda *_args, **_options: None)
    monkeypatch.setattr(resolver, "resume_command_for", lambda _sid: "main --resume OLD" if seen.conversation else None)
    monkeypatch.setattr(resolver, "_spawn_hook", None)
    monkeypatch.setattr(resolver, "_wake_hook", hook)
    monkeypatch.setattr(resolver, "_spawn_locks", {})
    monkeypatch.delenv("CPC_E2E", raising=False)
    yield seen
    pty_sessions.pop(SID, None)
    input_ready.forget(SID)


# --- the terminal's own start ---

def test_a_tab_with_no_terminal_and_a_conversation_is_asked_once_before_the_lock_and_its_terminal_is_made(doors):
    run(resolver.ensure_pty_session_for(SID))
    assert doors.asked == [SID] and doors.under_spawn_lock == [False] and doors.spawned == [SID]


def test_a_shell_left_alone_is_not_asked_by_the_terminal_s_start(doors):
    doors.tmux = True
    run(resolver.ensure_pty_session_for(SID))
    assert doors.asked == []


def test_a_tab_with_no_conversation_is_not_asked(doors):
    doors.conversation = False
    run(resolver.ensure_pty_session_for(SID))
    assert doors.asked == [] and doors.spawned == [SID]


def test_a_tab_whose_terminal_is_live_is_not_asked(doors, monkeypatch):
    monkeypatch.setitem(pty_sessions, SID, SimpleNamespace(exit_event=asyncio.Event()))
    run(resolver.ensure_pty_session_for(SID))
    assert doors.asked == [] and doors.spawned == []


def test_a_sleeping_tab_is_asked_whether_or_not_a_conversation_is_found(doors, isolated_state):
    isolated_state.sessions_meta[SID].sleep = SleepMark(claude_sid="c1", record="/record.jsonl", slept_at=1)
    doors.conversation = False
    run(resolver.ensure_pty_session_for(SID))
    assert doors.asked == [SID]


@pytest.mark.parametrize("failure", ["answers no", "breaks"])
def test_a_tab_that_could_not_be_moved_is_opened_where_it_is(doors, monkeypatch, failure):
    async def broken(_sid):
        raise RuntimeError("the hook broke")
    if failure == "answers no":
        doors.answer = False
    else:
        monkeypatch.setattr(resolver, "_wake_hook", broken)
    assert run(resolver.move_before_reopening(SID)) is (failure == "breaks")
    run(resolver.ensure_pty_session_for(SID))
    assert doors.spawned == [SID]


# --- the screen's terminal ---

def _open_screen(monkeypatch) -> None:
    async def stops_here(*_args):
        raise LookupError("the start is over")
    monkeypatch.setattr(routes, "send_connect_snapshot", stops_here)
    monkeypatch.setattr(routes, "_pump_from_client", lambda *_args: asyncio.sleep(0))
    with pytest.raises(LookupError):
        run(routes.pty_socket(_Socket(), SID))


def test_the_screen_asks_for_a_tab_with_no_terminal_before_it_takes_the_spawn_lock(doors, monkeypatch):
    _open_screen(monkeypatch)
    assert doors.asked == [SID] and doors.under_spawn_lock == [False] and doors.spawned == [SID]


def test_the_screen_does_not_ask_for_a_shell_left_alone(doors, monkeypatch):
    doors.tmux = True
    _open_screen(monkeypatch)
    assert doors.asked == []


def test_the_screen_opens_a_tab_that_could_not_be_moved_where_it_is(doors, monkeypatch):
    doors.answer = False
    _open_screen(monkeypatch)
    assert doors.asked == [SID] and doors.spawned == [SID]


# --- the first message ---

@pytest.fixture
def first(doors, monkeypatch) -> SimpleNamespace:
    """The first message to a launcher's tab with a shell left in its pane: `doors.order` also holds the terminal's start
    and the claude's look, and `doors.typed` what was typed into the shell."""
    async def ensure(_sid):
        doors.order.append("ensure")

    async def launches(*_args):
        doors.order.append("launch")
        return {"ok": True, "launched": True}

    doors.tmux = True
    monkeypatch.setattr(first_message, "uses_launcher", lambda _sid: True)
    monkeypatch.setattr(first_message, "ensure_pty_session_for", ensure)
    monkeypatch.setattr(first_message, "claude_in_pane", lambda _sid: False)
    monkeypatch.setattr(first_message, "_launch", launches)
    monkeypatch.setattr(first_message, "tmux_send_keys",
                        lambda session_id, **keys: doors.typed.append((session_id, keys)) or True)
    return doors


def test_the_first_message_asks_for_a_shell_before_the_terminal_start_and_outside_both_locks(first):
    assert run(first_message.launch_with_first_message(SID, "hello")) == {"ok": True, "launched": True}
    assert first.order == ["hook", "ensure", "launch"]
    assert (first.asked, first.under_spawn_lock, first.deciding) == ([SID], [False], [False])


def test_the_first_message_does_not_type_a_second_opening_after_the_move_reopened_the_tab(first):
    first.moves = True
    assert run(first_message.launch_with_first_message(SID, "hello")) is None     # the caller sends it as a message
    assert first.reopened == 1 and first.typed == [] and "launch" not in first.order


def test_the_first_message_goes_on_where_the_tab_is_when_it_could_not_be_moved(first):
    first.answer = False
    assert run(first_message.launch_with_first_message(SID, "hello")) == {"ok": True, "launched": True}
    assert first.order == ["hook", "ensure", "launch"]


def test_the_first_message_asks_nothing_for_a_tab_with_no_conversation(first):
    first.conversation = False
    run(first_message.launch_with_first_message(SID, "hello"))
    assert first.asked == []


def test_a_tab_that_is_not_a_launcher_s_does_not_ask(first, monkeypatch):
    monkeypatch.setattr(first_message, "uses_launcher", lambda _sid: False)
    assert run(first_message.launch_with_first_message(SID, "hello")) is None
    assert first.asked == []
