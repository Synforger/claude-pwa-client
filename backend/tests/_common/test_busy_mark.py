"""The working mark of a tab follows the turn's own hooks: `Stop` lowers it, `UserPromptSubmit` raises it, and an Escape that
took the text back lowers it (`backend/_common/busy_mark.py`, `routes/hooks.py`). An ask that is answered at the `Stop` can
ask the next question at once, instead of being refused for the 0.3 seconds the record's watcher and the screen need."""
from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone

import httpx2
import pytest
from fastapi import FastAPI

import backend._common.state as state_mod
import backend.routes.hooks as hooks_router
import backend.terminal.prompt_detector_loop as detector_loop
import backend.terminal.routes as terminal_routes
from backend._common.busy_mark import lower_busy_at_interrupt, lower_busy_at_stop, raise_busy_at_prompt
from backend.ask import turn_waiters
from backend.jsonl.session_status import update_busy
from backend.routes.overview import busy_reason, is_busy
from backend.terminal.prompt_detector import DetectorState, update_pane_working
from backend.tests.async_run import run
from backend.tests.routes.test_hooks_router import (  # noqa: F401  (= fixtures of the hooks' own tests)
    captured_pushes, fake_agents, fake_bindings,
)

TAB = "ses_head"


@pytest.fixture
def tab(isolated_state, monkeypatch):
    """A tab that has a stream state and nothing else (= no `agent_status`), working: the record and the screen both say so."""
    state = state_mod.StreamState(agent_id="a", busy=True, pane_working=True)
    isolated_state.stream_states[TAB] = state
    told: list[str] = []
    monkeypatch.setattr(state_mod.sessions_overview, "notify", lambda: told.append("notified"))
    state.told = told
    return state


def test_a_stop_with_nothing_queued_ends_the_working_mark_and_tells_the_overview(tab):
    assert is_busy(TAB)
    assert lower_busy_at_stop(TAB) is True
    assert (tab.busy, tab.pane_working, is_busy(TAB), busy_reason(TAB)) == (False, False, False, None)
    assert tab.told == ["notified"]


def test_a_stop_that_changes_nothing_tells_nobody_and_still_counts_the_turn_as_over(tab):
    tab.busy = tab.pane_working = False
    assert lower_busy_at_stop(TAB) is True and tab.told == []


def test_a_stop_while_sends_are_queued_leaves_the_mark_up(tab):
    tab.queued_sends = 1
    assert lower_busy_at_stop(TAB) is False
    assert (tab.busy, tab.pane_working, tab.queued_sends) == (True, True, 1)
    assert busy_reason(TAB) == "pane_working,busy,queued_sends=1" and tab.told == []


def test_a_stop_leaves_the_operators_stop_as_it_is(tab):
    tab.user_stopped = True
    lower_busy_at_stop(TAB)
    assert tab.user_stopped is True
    tab.user_stopped = False
    lower_busy_at_stop(TAB)
    assert tab.user_stopped is False


def test_a_tab_without_a_state_has_nothing_to_lower_or_raise(isolated_state):
    assert lower_busy_at_stop("ses_none") is False and raise_busy_at_prompt("ses_none") is False
    assert lower_busy_at_interrupt("ses_none") is False


def test_a_tool_row_after_the_stop_raises_the_mark_again(tab):
    lower_busy_at_stop(TAB)
    update_busy(TAB, {"type": "assistant", "message": {"role": "assistant", "stop_reason": "tool_use",
                                                       "content": [{"type": "tool_use", "id": "t", "name": "Read",
                                                                    "input": {}}]}})
    assert tab.busy is True and is_busy(TAB)


def test_a_prompt_raises_the_mark_as_the_first_row_of_the_turn_does(tab):
    tab.busy = tab.pane_working = False
    tab.user_stopped = True
    tab.queued_sends = 2
    assert raise_busy_at_prompt(TAB) is True
    assert (tab.busy, tab.user_stopped, tab.queued_sends) == (True, False, 2)
    assert tab.told == ["notified"]
    assert raise_busy_at_prompt(TAB) is False and tab.told == ["notified"]


def test_a_stop_that_comes_after_the_next_prompt_loses_to_it_by_arriving_first(tab):
    """Pairs: whichever hook arrives last decides, so a prompt that follows the stop leaves the tab working."""
    lower_busy_at_stop(TAB)
    raise_busy_at_prompt(TAB)
    assert is_busy(TAB)


def test_an_escape_that_ended_the_turn_ends_the_mark_and_drops_the_queue(tab):
    tab.queued_sends = 2
    assert lower_busy_at_interrupt(TAB) is True
    assert (tab.busy, tab.pane_working, tab.queued_sends, busy_reason(TAB)) == (False, False, 0, None)
    assert tab.told == ["notified"]
    assert lower_busy_at_interrupt(TAB) is False and tab.told == ["notified"]


def test_a_queue_alone_that_an_escape_drops_is_told_to_the_overview(tab):
    tab.busy = tab.pane_working = False
    tab.queued_sends = 1
    assert lower_busy_at_interrupt(TAB) is True and tab.queued_sends == 0 and tab.told == ["notified"]


def test_a_stopped_escape_lowers_the_marks_and_forgets_the_spinner(tab, tmp_path, monkeypatch):
    record = tmp_path / "head.jsonl"
    record.write_text("")
    state = DetectorState()
    state.last_spinner_change_at = 100.0
    monkeypatch.setitem(detector_loop._detector_states, TAB, state)
    monkeypatch.setattr(terminal_routes, "read_input_box", lambda session_id: "")
    monkeypatch.setattr(terminal_routes, "ESCAPE_POLL_SEC", 0.001)
    tab.queued_sends = 1
    sent = terminal_routes._EscapeSent(jsonl_path=record, pos=0, box_before="", started=time.monotonic())
    record.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": [
        {"type": "text", "text": "[Request interrupted by user]"}]}}) + "\n")
    escaped = run(terminal_routes._escape_settled(TAB, sent))
    assert escaped.stopped is True and escaped.restored is False
    assert (tab.busy, tab.pane_working, tab.queued_sends, busy_reason(TAB)) == (False, False, 0, None)
    assert state.last_spinner_change_at == float("-inf")


def test_a_restored_escape_lowers_the_mark_and_an_escape_that_took_nothing_does_not(tab, monkeypatch):
    boxes = iter(["", "the text that came back"])
    monkeypatch.setattr(terminal_routes, "read_input_box", lambda session_id: next(boxes))
    monkeypatch.setattr(terminal_routes, "ESCAPE_POLL_SEC", 0.001)
    monkeypatch.setattr(terminal_routes, "ESCAPE_SETTLE_SEC", 0.001)
    sent = terminal_routes._EscapeSent(jsonl_path=None, pos=0, box_before="", started=time.monotonic())
    escaped = run(terminal_routes._escape_settled(TAB, sent))
    assert escaped.restored is True and tab.busy is False and tab.restored_at is not None

    tab.busy = True
    monkeypatch.setattr(terminal_routes, "read_input_box", lambda session_id: "")
    monkeypatch.setattr(terminal_routes, "VOICE_INTERRUPT_WAIT_SEC", 0.02)
    sent = terminal_routes._EscapeSent(jsonl_path=None, pos=0, box_before="", started=time.monotonic())
    assert run(terminal_routes._escape_settled(TAB, sent)).restored is False and tab.busy is True


def _prompt_row(written_at: float) -> dict:
    """A plain user row of the record, as Claude Code writes the first row of a turn."""
    stamp = datetime.fromtimestamp(written_at, timezone.utc).isoformat().replace("+00:00", "Z")
    return {"type": "user", "timestamp": stamp, "message": {"role": "user", "content": "count to three thousand"}}


def test_a_prompt_row_the_watcher_reads_after_a_restored_escape_does_not_raise_the_mark_again(tab):
    """The row of the taken-back turn read after the Escape must not leave `busy` up until the idle watchdog."""
    written_at = time.time() - 0.5
    lower_busy_at_interrupt(TAB, restored=True)
    tab.told.clear()
    update_busy(TAB, _prompt_row(written_at))
    assert (tab.busy, is_busy(TAB), tab.told) == (False, False, [])


def test_a_prompt_row_written_after_a_restored_escape_raises_the_mark(tab):
    lower_busy_at_interrupt(TAB, restored=True)
    update_busy(TAB, _prompt_row(time.time() + 0.5))
    assert tab.busy is True and is_busy(TAB)


def test_a_prompt_row_without_a_restored_escape_raises_the_mark_as_before(tab):
    tab.busy = tab.pane_working = False
    update_busy(TAB, _prompt_row(time.time() - 60))
    assert tab.busy is True
    lower_busy_at_interrupt(TAB)                                  # a stopped escape notes no time
    assert tab.restored_at is None
    update_busy(TAB, _prompt_row(time.time() - 60))
    assert tab.busy is True


def test_the_spinner_line_the_screen_still_shows_after_the_stop_is_not_a_live_spinner(monkeypatch):
    state = DetectorState()
    monkeypatch.setitem(detector_loop._detector_states, TAB, state)
    assert update_pane_working(state, 47, 100.0) is True
    detector_loop.note_turn_ended(TAB)
    assert update_pane_working(state, 47, 100.5) is False          # the same seconds: the line is a leftover
    assert update_pane_working(state, 48, 101.0) is True            # the next turn's spinner counts up


def test_a_tab_the_detector_has_not_looked_at_has_nothing_to_forget():
    detector_loop.note_turn_ended("ses_unlooked")


def _hook(app: FastAPI, payload: dict) -> None:
    async def post() -> None:
        async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://backend") as client:
            assert (await client.post("/hooks/event", json=payload)).status_code == 200
    run(post())


def test_the_stop_hook_lowers_the_mark_before_the_waiting_ask_is_answered(fake_agents, fake_bindings, captured_pushes,
                                                                          isolated_state, monkeypatch):
    fake_bindings("primary", "claude-internal-uuid")
    state = state_mod.StreamState(agent_id="primary", busy=True, pane_working=True)
    isolated_state.stream_states["primary"] = state
    monkeypatch.setattr(turn_waiters, "_waiters", {})
    app = FastAPI()
    app.include_router(hooks_router.router)
    seen: list[str | None] = []
    hands_over = turn_waiters.turn_ended

    def hand_over(*args) -> None:
        seen.append(busy_reason("primary"))                     # what the ask's wait finds at the moment it is ended
        hands_over(*args)
    monkeypatch.setattr(turn_waiters, "turn_ended", hand_over)

    async def scenario() -> None:
        waiter = turn_waiters.start_waiting("primary")
        answer = turn_waiters.expect_answer(waiter)
        payload = {"hook_event_name": "Stop", "session_id": "claude-internal-uuid", "cwd": fake_agents["cwd"],
                   "last_assistant_message": "The tavern is quiet."}
        async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://backend") as client:
            assert (await client.post("/hooks/event", json=payload)).status_code == 200
        await asyncio.wait_for(answer, 1)
    run(scenario())
    assert seen == [None]                                       # the answer finds the tab not working


def test_the_prompt_hook_raises_the_mark(fake_agents, fake_bindings, captured_pushes, isolated_state):
    fake_bindings("primary", "claude-internal-uuid")
    state = state_mod.StreamState(agent_id="primary", busy=False, user_stopped=True)
    isolated_state.stream_states["primary"] = state
    app = FastAPI()
    app.include_router(hooks_router.router)
    _hook(app, {"hook_event_name": "UserPromptSubmit", "session_id": "claude-internal-uuid", "cwd": fake_agents["cwd"],
                "prompt": "hello"})
    assert state.busy is True and state.user_stopped is False
