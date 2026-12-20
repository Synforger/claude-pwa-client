"""The launch a restart interrupts is remembered (`terminal/input_ready.py`, `terminal/first_message.py`).

A launch typed into a pane and not announced yet is written to a file of the state folder, so that a backend that starts
again does not take the pane for one that takes keys and type a message into its shell (the table of the design, L1 to
L3). The mark is written once the keys are in, and goes when the launch ends in any way.
"""
from __future__ import annotations

import asyncio
import json
import time

import pytest

import backend.routes.agent_messages as am
import backend.terminal.first_message as fm
import backend.terminal.receipt as receipt
import backend.terminal.runner as runner
from backend.terminal import input_ready
from backend.terminal.pty_discover import PaneState
from backend.tests.terminal.test_launch_in_flight import SID, clean_state  # noqa: F401  (= the tab's flags are cleared)

OTHER = "ses_other"


class _Tab:
    """The part of a tab's definition a first-message launch reads: not a child, no tier, no conversation asleep."""
    child = False
    tier_tab = None
    tier = None
    parent_id = None

    def sleeping_claude_sid(self):
        return None


@pytest.fixture(autouse=True)
def tabs(monkeypatch):
    """The tabs the marks may name, and no launch in flight for either when a test begins."""
    for sid in (SID, OTHER):
        monkeypatch.setitem(fm.sessions_meta, sid, _Tab())
        input_ready.forget(sid)
    monkeypatch.setattr(input_ready, "_launch_started", {})


def _write(path, marks: dict) -> None:
    path.write_text(json.dumps(marks), encoding="utf-8")


def _on_file(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _run(coroutine):
    return asyncio.run(coroutine)


# --- L1 to L3: what a starting backend reads back ----------------------------------------------------------------------------

def test_l1_with_no_mark_nothing_is_in_flight(isolated_launch_marks):
    assert input_ready.restore_launch_marks() == []
    assert not input_ready.launching(SID)


def test_l2_a_launch_typed_a_moment_before_the_stop_is_in_flight_again_from_the_time_it_was_typed(isolated_launch_marks):
    _write(isolated_launch_marks, {SID: time.time() - 30})
    assert input_ready.restore_launch_marks() == [SID]
    assert input_ready.launching(SID)
    elapsed = time.monotonic() - input_ready._launch_started[SID]
    assert 29 < elapsed < 40                       # counted from the typing, not from the start of the backend
    assert SID not in input_ready._events          # the flag is not lowered: nothing waits on a timer


def test_l2_a_send_while_the_restored_launch_is_in_flight_is_held_and_not_typed(isolated_launch_marks, monkeypatch):
    _write(isolated_launch_marks, {SID: time.time() - 5})
    input_ready.restore_launch_marks()
    monkeypatch.setattr(fm, "uses_launcher", lambda _sid: False)     # no second launch is decided for the tab
    answer = None

    async def scenario():
        nonlocal answer
        answer = fm.hold_while_launching(SID, "hello", "l2-send")
        assert fm.holds_messages(SID)
        input_ready.mark_ready(SID)

        async def screen_up(*_a, **_k):
            return True

        async def delivered(*_a, **_k):
            return receipt.Taken(receipt.Stage.DELIVERED, {"ok": True})
        monkeypatch.setattr("backend.terminal.receipt.deliver_to_woken", delivered)
        monkeypatch.setattr("backend.terminal.receipt.wait_for_claude_screen", screen_up)
        await asyncio.gather(*fm._typers.values())
    _run(scenario())
    assert answer["launched"] is True and answer["hold_id"]


def test_l3_a_mark_past_the_limit_or_of_a_tab_that_is_gone_is_dropped_when_read(isolated_launch_marks, monkeypatch):
    _write(isolated_launch_marks, {SID: time.time() - input_ready.LAUNCH_GIVE_UP_SEC - 1,
                                   OTHER: time.time() - 5, "ses_gone": time.time() - 5})
    assert input_ready.restore_launch_marks() == [OTHER]
    assert not input_ready.launching(SID) and not input_ready.launching("ses_gone")
    assert list(_on_file(isolated_launch_marks)) == [OTHER]


@pytest.mark.parametrize("content", ["not json", "[1, 2]", '{"ses_slow": "yesterday"}', '{"ses_slow": true}',
                                     '{"ses_slow": null}', '{"ses_slow": -5}', ""])
def test_a_file_that_cannot_be_read_starts_the_backend_with_no_launch_in_flight(isolated_launch_marks, content):
    isolated_launch_marks.write_text(content, encoding="utf-8")
    assert input_ready.restore_launch_marks() == []
    assert not input_ready.launching(SID)


# --- what the panes say after the start --------------------------------------------------------------------------------------

@pytest.fixture
def panes(monkeypatch):
    """What `scan_panes` finds for each tab and whether the pane shows Claude's input. → the table to fill."""
    state = {"panes": {}, "claude_screen": set()}
    monkeypatch.setattr(fm, "scan_panes", lambda ids: {sid: state["panes"][sid] for sid in ids if sid in state["panes"]})
    monkeypatch.setattr("backend.terminal.receipt.pane_text", lambda sid: "screen" if sid in state["claude_screen"] else "$ ")
    monkeypatch.setattr(fm, "claude_tui_owns_screen", lambda text: text == "screen")
    return state


def test_a_restored_launch_whose_pane_is_gone_or_shows_claudes_input_ends_and_one_still_starting_stays(
        isolated_launch_marks, panes):
    for sid in ("ses_gone", "ses_up", "ses_slow_shell"):
        fm.sessions_meta[sid] = object()
    now = time.time()
    _write(isolated_launch_marks, {"ses_gone": now - 5, "ses_up": now - 5, "ses_slow_shell": now - 5})
    restored = input_ready.restore_launch_marks()
    panes["panes"].update({"ses_up": PaneState(has_session=True, runs_claude=True),
                           "ses_slow_shell": PaneState(has_session=True, runs_claude=False)})
    panes["claude_screen"].add("ses_up")
    _run(fm.settle_restored_launches(restored))
    assert not input_ready.launching("ses_gone") and not input_ready.launching("ses_up")
    assert input_ready.launching("ses_slow_shell")
    assert list(_on_file(isolated_launch_marks)) == ["ses_slow_shell"]
    for sid in ("ses_gone", "ses_up", "ses_slow_shell"):
        fm.sessions_meta.pop(sid, None)


# --- when the mark is written and when it goes -------------------------------------------------------------------------------

@pytest.fixture
def launch_typed(monkeypatch, tmp_path):
    """The first-message launch of a tab with no claude, with its keys going in or not. → the table that says which."""
    outcome = {"keys_go_in": True}

    def keys(_sid, text=None, key=None, enter=False):
        return outcome["keys_go_in"]

    async def typeable(_sid, _timeout):
        return True

    async def nothing(*_a, **_k):
        return None
    monkeypatch.setattr(fm, "tmux_send_keys", keys)
    monkeypatch.setattr(fm, "wait_until_typeable", typeable)
    monkeypatch.setattr(fm, "register_claude_when_ready", nothing)
    monkeypatch.setattr(fm, "ensure_pty_session_for", nothing)
    monkeypatch.setattr(fm, "uses_launcher", lambda _sid: True)
    monkeypatch.setattr(fm, "claude_in_pane", lambda _sid: False)
    monkeypatch.setattr(fm, "resume_command_for", lambda _sid: None)
    monkeypatch.setattr(fm, "_uploads_dir", lambda: tmp_path / "uploads")
    monkeypatch.setattr(fm, "first_message_command", lambda _sid, _file: "launch")
    return outcome


def test_the_mark_is_written_when_the_keys_of_the_launch_are_in(launch_typed, isolated_launch_marks):
    before = time.time()
    assert _run(fm.launch_with_first_message(SID, "hello"))["launched"] is True
    assert before <= _on_file(isolated_launch_marks)[SID] <= time.time()
    assert (isolated_launch_marks.stat().st_mode & 0o777) == 0o600


def test_a_launch_that_was_not_typed_leaves_no_mark(launch_typed, isolated_launch_marks):
    launch_typed["keys_go_in"] = False
    assert _run(fm.launch_with_first_message(SID, "hello")) == {"ok": False, "reason": "launch_failed"}
    assert not isolated_launch_marks.exists() or SID not in _on_file(isolated_launch_marks)
    assert SID not in input_ready._marks


def test_the_mark_goes_when_the_claude_announces_itself_or_the_launch_is_given_up_or_the_tab_goes(launch_typed,
                                                                                                isolated_launch_marks):
    for end in (input_ready.mark_ready, input_ready.abandon_launch, input_ready.forget):
        _run(fm.launch_with_first_message(SID, "hello"))
        assert SID in _on_file(isolated_launch_marks)
        end(SID)
        assert SID not in _on_file(isolated_launch_marks)
        input_ready.forget(SID)


def test_no_mark_is_written_for_a_launch_whose_claude_announced_itself_while_the_keys_went_in(launch_typed, monkeypatch):
    def keys_then_announce(sid, text=None, key=None, enter=False):
        if enter:
            input_ready.mark_ready(sid)
        return True
    monkeypatch.setattr(fm, "tmux_send_keys", keys_then_announce)
    _run(fm.launch_with_first_message(SID, "hello"))
    assert SID not in input_ready._marks


def test_the_alias_of_a_new_pane_writes_its_mark_once_typed(monkeypatch, isolated_launch_marks):
    async def prompt(*_a, **_k):
        return None
    monkeypatch.setattr(runner, "wait_for_prompt", prompt)
    monkeypatch.setattr(runner, "tmux_send_keys", lambda _sid, text=None, enter=False: True)
    input_ready.mark_starting(SID)
    _run(runner._send_launch_alias(SID, "agent_a"))
    assert SID in _on_file(isolated_launch_marks)


def test_the_alias_that_was_not_typed_writes_no_mark(monkeypatch, isolated_launch_marks):
    async def prompt(*_a, **_k):
        return None
    monkeypatch.setattr(runner, "wait_for_prompt", prompt)
    monkeypatch.setattr(runner, "tmux_send_keys", lambda _sid, text=None, enter=False: False)
    input_ready.mark_starting(SID)
    _run(runner._send_launch_alias(SID, "agent_a"))
    assert SID not in input_ready._marks


def test_the_reopening_typed_for_a_message_to_a_sleeping_tab_writes_its_mark(monkeypatch, isolated_launch_marks):
    async def nothing(*_a, **_k):
        return None
    monkeypatch.setattr(am, "claude_in_pane", lambda _sid: False)
    monkeypatch.setattr(am, "resume_command_for", lambda _sid: "agent_a --resume claude-a")
    monkeypatch.setattr(am, "tmux_send_keys", lambda _sid, text=None, key=None, enter=False: True)
    monkeypatch.setattr(am, "register_claude_when_ready", nothing)
    assert _run(am._reopen_in_shell(SID)) is True
    assert SID in _on_file(isolated_launch_marks)
