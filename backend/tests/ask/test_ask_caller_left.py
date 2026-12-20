"""A caller that closes its connection has its question stopped (`backend/ask/ask_turn.py`): before the typing the
preparation is cancelled and nothing is typed; from the typing on Escape is pressed once and the tab's wait is held until
Claude Code has taken it, unless the turn has ended already. The tab, the keys and the record are made up; the caller's
connection is a flag the test sets."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import backend.terminal.routes as terminal_routes
from backend._common.state import StreamState
from backend.ask import ask_turn, limit_watch, turn_waiters
from backend.routes.overview import busy_reason
from backend.tests.ask.conftest import TAB
from backend.tests.async_run import run
from backend.tests.limit_samples import iso, limit_notice_row, limit_stop_row, message_row

SAVED = "7565f8b3-672d-46fe-8ad7-7f22afeae9d5"
CANCELLED = "Automatic continue cancelled · /rate-limit-options to re-arm"
BOOKED = "Usage limit reached · continuing automatically at 8:30am · esc to cancel"


@pytest.fixture(autouse=True)
def running(monkeypatch):
    """The backend runs when a test begins, and again for the tests after it."""
    monkeypatch.setattr(turn_waiters, "_stopping", False)


@pytest.fixture
def caller(head, monkeypatch):
    """The program that asked: `gone` is what the door asks, `leave_in` sets it after some time. The waits are short, and
    the tab's answer does not come by itself."""
    door = SimpleNamespace(is_gone=False, asked=0)

    async def gone() -> bool:
        door.asked += 1
        return door.is_gone

    def leave_in(seconds: float) -> None:
        asyncio.get_running_loop().call_later(seconds, lambda: setattr(door, "is_gone", True))
    door.gone, door.leave_in = gone, leave_in
    head.answers = False
    monkeypatch.setattr(ask_turn, "CALLER_POLL_SEC", 0.01)
    monkeypatch.setattr(limit_watch, "POLL_SEC", 0.01)
    monkeypatch.setattr(limit_watch, "SHORT_POLL_SEC", 0.01)
    monkeypatch.setattr(limit_watch, "CANCEL_WAIT_SEC", 0.2)
    monkeypatch.setattr(terminal_routes, "_stop_clears", {})
    return door


def _left(coroutine) -> dict:
    """The ask ends as `ask_caller_left`, with the tab's wait given up."""
    with pytest.raises(HTTPException) as caught:
        run(asyncio.wait_for(coroutine, 5))
    assert (caught.value.status_code, caught.value.detail["code"]) == (499, "ask_caller_left")
    assert turn_waiters._waiters == {}
    return caught.value.detail["params"]


def _write(path, *rows) -> None:
    with path.open("a", encoding="utf-8") as file:
        file.writelines(json.dumps(row) + "\n" for row in rows)


def test_a_caller_that_leaves_after_the_typing_has_its_turn_stopped_with_one_escape(head, caller, caplog):
    caplog.set_level(logging.INFO)
    head.after_typing = lambda: caller.leave_in(0.05)
    assert _left(ask_turn.ask(TAB, "hello", timeout_sec=30, gone=caller.gone)) == {"id": TAB, "stage": "typed"}
    assert head.typed == [("hello", False)] and head.keys == ["Escape"]
    assert f"ask: the caller left session={TAB} stage=typed escape=pressed" in caplog.text


def test_the_wait_is_held_until_claude_code_has_taken_the_escape_and_then_given_up(head, caller, monkeypatch):
    log: list[str] = []

    def press() -> None:
        async def clearing() -> None:
            await asyncio.sleep(0.15)
            log.append("cleared")
        terminal_routes._stop_clears[TAB] = asyncio.get_running_loop().create_task(clearing())
    head.after_escape = press
    head.after_typing = lambda: caller.leave_in(0.02)

    async def scenario() -> None:
        asking = asyncio.ensure_future(ask_turn.ask(TAB, "hello", timeout_sec=30, gone=caller.gone))
        while not head.keys:
            await asyncio.sleep(0.01)
        # the Escape is in and not yet taken: the next ask is still refused, and the caller's answer waits
        assert not asking.done() and TAB in turn_waiters._waiters
        with pytest.raises(HTTPException):
            await asking
        log.append("answered")
    run(asyncio.wait_for(scenario(), 5))
    assert log == ["cleared", "answered"] and turn_waiters._waiters == {}


def test_the_wait_for_the_escape_has_a_limit_and_leaves_the_clearing_running(head, caller, monkeypatch):
    monkeypatch.setattr(ask_turn, "ASK_ESCAPE_WAIT_SEC", 0.05)
    clearings: list[asyncio.Task] = []

    def press() -> None:
        clearing = asyncio.get_running_loop().create_task(asyncio.sleep(0.3))
        terminal_routes._stop_clears[TAB] = clearing
        clearings.append(clearing)
    head.after_escape = press
    head.after_typing = lambda: caller.leave_in(0.02)
    started = time.monotonic()
    _left(ask_turn.ask(TAB, "hello", timeout_sec=30, gone=caller.gone))
    assert time.monotonic() - started < 0.25 and not clearings[0].done() and not clearings[0].cancelled()


def test_the_next_ask_goes_through_once_the_stopped_one_is_over(head, caller):
    head.after_typing = lambda: caller.leave_in(0.02)
    _left(ask_turn.ask(TAB, "first", timeout_sec=30, gone=caller.gone))
    head.after_typing = None
    head.answers = True
    assert run(ask_turn.ask(TAB, "second", timeout_sec=30))["answer"] == "the answer"


def test_the_next_ask_goes_through_at_once_after_an_escape_that_interrupted_the_turn(head, caller, tmp_path, monkeypatch,
                                                                                  isolated_state):
    """The turn was working in all the tab's marks (= the record's, the screen's, the queue's) when the caller left; the
    Escape that stops it writes Claude Code's interruption row, and the wait for it ends with the marks down, so the
    next ask is not refused for the time the record's watcher and the screen need."""
    monkeypatch.setattr(ask_turn, "busy_reason", busy_reason)
    state = isolated_state.stream_states[TAB] = StreamState()
    record = tmp_path / "head.jsonl"
    record.write_text("")
    monkeypatch.setattr(terminal_routes, "read_input_box", lambda session_id: "")
    monkeypatch.setattr(terminal_routes, "ESCAPE_POLL_SEC", 0.001)

    def press() -> None:
        sent = terminal_routes._EscapeSent(jsonl_path=record, pos=0, box_before="", started=time.monotonic())
        _write(record, message_row("i", None, "user", [{"type": "text", "text": "[Request interrupted by user]"}],
                                   iso(time.time())))
        terminal_routes._stop_clears[TAB] = asyncio.get_running_loop().create_task(
            terminal_routes._escape_settled(TAB, sent))
    def typed() -> None:
        state.busy, state.pane_working, state.queued_sends = True, True, 1
        caller.leave_in(0.02)
    head.after_escape = press
    head.after_typing = typed
    _left(ask_turn.ask(TAB, "first", timeout_sec=30, gone=caller.gone))
    assert busy_reason(TAB) is None
    head.after_typing = None
    head.answers = True
    assert run(ask_turn.ask(TAB, "second", timeout_sec=30))["answer"] == "the answer"


def test_a_turn_that_ran_out_of_time_is_stopped_and_the_escape_is_waited_for_as_for_a_caller_that_left(head, caller):
    log: list[str] = []

    def press() -> None:
        async def clearing() -> None:
            await asyncio.sleep(0.15)
            log.append("cleared")
        terminal_routes._stop_clears[TAB] = asyncio.get_running_loop().create_task(clearing())
    head.after_escape = press
    with pytest.raises(HTTPException) as caught:
        run(asyncio.wait_for(ask_turn.ask(TAB, "hello", timeout_sec=0.05), 5))
    log.append("answered")
    assert caught.value.detail["code"] == "ask_timeout" and head.keys == ["Escape"]
    assert log == ["cleared", "answered"] and turn_waiters._waiters == {}


def test_a_turn_that_is_working_by_no_sign_the_tab_gives_is_stopped_all_the_same(head, caller, monkeypatch):
    """Right after the typing the tab says it is not working (= no state yet, no row yet, no spinner yet): the turn is the
    ask's own, and what decides is that nothing ended it."""
    monkeypatch.setattr(ask_turn, "busy_reason", lambda session_id: None)
    head.busy = False
    head.after_typing = lambda: caller.leave_in(0)
    _left(ask_turn.ask(TAB, "hello", timeout_sec=30, gone=caller.gone))
    assert head.keys == ["Escape"]


def test_a_caller_that_leaves_while_the_tab_wakes_has_nothing_typed(head, caller, monkeypatch):
    async def wake(session_id: str) -> bool:
        caller.leave_in(0.03)
        await asyncio.Event().wait()
        return True
    monkeypatch.setattr(ask_turn, "wake_tab", wake)
    assert _left(ask_turn.ask(TAB, "hello", gone=caller.gone))["stage"] == "before_typing"
    assert head.typed == [] and head.keys == []


def test_a_caller_that_leaves_while_a_clear_opens_has_nothing_typed_after_it(head, caller, monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    head.opens = False
    original = ask_turn.pty_send

    async def send(*args, **options):
        caller.leave_in(0.03)
        return await original(*args, **options)
    monkeypatch.setattr(ask_turn, "pty_send", send)
    assert _left(ask_turn.ask(TAB, "hello", fresh=True, gone=caller.gone))["stage"] == "before_typing"
    assert head.typed == [("/clear", None)] and head.keys == []
    assert f"ask: the caller left session={TAB} stage=before_typing escape=not_needed" in caplog.text


def test_a_caller_that_leaves_while_a_resume_opens_has_the_search_closed_with_one_escape(head, caller, monkeypatch,
                                                                                         caplog):
    caplog.set_level(logging.INFO)
    head.opens = False
    original = ask_turn.pty_send

    async def send(*args, **options):
        caller.leave_in(0.03)
        return await original(*args, **options)
    monkeypatch.setattr(ask_turn, "pty_send", send)
    assert _left(ask_turn.ask(TAB, "hello", gone=caller.gone, resume=SAVED))["stage"] == "before_typing"
    assert head.typed == [(f"/resume {SAVED}", None)] and head.keys == ["Escape"]
    assert f"ask: the caller left session={TAB} stage=before_typing escape=pressed" in caplog.text


def test_a_caller_that_leaves_while_a_branch_opens_has_the_search_closed_with_one_escape(head, caller, monkeypatch):
    original = ask_turn.pty_send

    async def send(session_id, payload, key, **options):
        if payload.get("text") == "/branch":
            head.typed.append(("/branch", None))
            caller.leave_in(0.03)
            return {"ok": True}                     # typed, and no conversation opens
        return await original(session_id, payload, key, **options)
    monkeypatch.setattr(ask_turn, "pty_send", send)
    assert _left(ask_turn.ask(TAB, "hello", gone=caller.gone, resume=SAVED, fork=True))["stage"] == "before_typing"
    assert head.typed == [(f"/resume {SAVED}", None), ("/branch", None)] and head.keys == ["Escape"]


def test_an_answer_that_is_there_first_is_given_and_no_escape_is_pressed(head, caller):
    head.after_typing = lambda: (turn_waiters.turn_ended(TAB, "just in time"), setattr(caller, "is_gone", True))
    assert run(ask_turn.ask(TAB, "hello", timeout_sec=30, gone=caller.gone))["answer"] == "just in time"
    assert head.keys == []


def test_a_usage_limit_that_is_there_first_is_answered_held_and_no_escape_is_pressed(head, caller, tmp_path):
    record = tmp_path / "head.jsonl"
    _write(record, message_row("old", None, "user", "earlier", iso(time.time() - 3600)))
    head.record = record

    def limit() -> None:
        now = iso(time.time())
        _write(record, message_row("q", None, "user", "the question", now), limit_stop_row("lim", "q", now))
        caller.is_gone = True
    head.after_typing = limit
    with pytest.raises(HTTPException) as caught:
        run(asyncio.wait_for(ask_turn.ask(TAB, "hello", timeout_sec=30, gone=caller.gone), 5))
    assert caught.value.detail["code"] == "ask_held" and head.keys == []


def test_a_booked_continuation_is_cancelled_for_a_caller_that_left_as_for_one_that_stayed(head, caller, tmp_path):
    record = tmp_path / "head.jsonl"
    _write(record, message_row("old", None, "user", "earlier", iso(time.time() - 3600)))
    head.record = record

    def limit() -> None:
        now = iso(time.time())
        _write(record, message_row("q", None, "user", "the question", now), limit_stop_row("lim", "q", now),
               limit_notice_row("note", "lim", now, BOOKED))
        caller.is_gone = True
    head.after_typing = limit
    head.after_escape = lambda: _write(record, limit_notice_row("c", "note", iso(time.time()), CANCELLED))
    with pytest.raises(HTTPException) as caught:
        run(asyncio.wait_for(ask_turn.ask(TAB, "hello", timeout_sec=30, gone=caller.gone), 5))
    assert caught.value.detail["params"]["continuation_cancelled"] is True and head.keys == ["Escape"]


def test_a_turn_that_was_interrupted_already_is_not_stopped_again(head, caller, tmp_path, caplog):
    caplog.set_level(logging.INFO)
    record = tmp_path / "head.jsonl"
    _write(record, message_row("old", None, "user", "earlier", iso(time.time() - 3600)))
    head.record = record

    def interrupted() -> None:
        now = iso(time.time())
        _write(record, message_row("q", None, "user", "the question", now),
               message_row("i", "q", "user", [{"type": "text", "text": "[Request interrupted by user]"}], now))
        caller.is_gone = True
    head.after_typing = interrupted
    _left(ask_turn.ask(TAB, "hello", timeout_sec=30, gone=caller.gone))
    assert head.keys == [] and "stage=typed escape=not_needed" in caplog.text


def test_the_caller_leaving_at_the_time_the_wait_runs_out_gets_one_escape_and_not_a_timeout(head, caller):
    head.after_typing = lambda: setattr(caller, "is_gone", True)
    _left(ask_turn.ask(TAB, "hello", timeout_sec=0.01, gone=caller.gone))
    assert head.keys == ["Escape"]


def test_a_stop_of_the_backend_at_the_same_look_wins_and_presses_nothing(head, caller):
    def both() -> None:
        def at_once() -> None:
            turn_waiters._waiters[TAB].leave()
            turn_waiters.end_waits()
        asyncio.get_running_loop().call_later(0.05, at_once)
    head.after_typing = both
    with pytest.raises(HTTPException) as caught:
        run(asyncio.wait_for(ask_turn.ask(TAB, "hello", timeout_sec=30), 5))
    assert (caught.value.status_code, caught.value.detail["code"]) == (500, "ask_unconfirmed")
    assert head.keys == [] and turn_waiters._waiters == {}


def test_a_check_of_the_connection_that_fails_leaves_the_ask_as_one_whose_caller_stays(head, caller, monkeypatch):
    async def broken() -> bool:
        raise OSError("no socket")
    head.answers = True
    assert run(ask_turn.ask(TAB, "hello", timeout_sec=30, gone=broken))["answer"] == "the answer"
    assert head.keys == []


def test_the_response_ending_tells_the_wait_of_a_stream_and_the_turn_is_stopped(head, caller):
    head.after_typing = None

    async def scenario() -> None:
        stream = await ask_turn.ask_stream(TAB, "hello", timeout_sec=30)
        await asyncio.sleep(0.05)
        assert head.keys == []
        stream.caller_left()
        for _ in range(100):
            if not turn_waiters._waiters:
                break
            await asyncio.sleep(0.01)
    run(asyncio.wait_for(scenario(), 5))
    assert head.keys == ["Escape"] and turn_waiters._waiters == {}


def test_a_stream_whose_caller_left_while_it_prepared_types_nothing(head, caller, monkeypatch):
    async def wake(session_id: str) -> bool:
        caller.leave_in(0.03)
        await asyncio.Event().wait()
        return True
    monkeypatch.setattr(ask_turn, "wake_tab", wake)
    assert _left(ask_turn.ask_stream(TAB, "hello", gone=caller.gone))["stage"] == "before_typing"
    assert head.typed == []


def test_the_continuation_of_a_usage_limit_is_cancelled_to_its_end_when_the_stream_is_closed_and_left(
        head, caller, tmp_path, monkeypatch):
    record = tmp_path / "head.jsonl"
    _write(record, message_row("old", None, "user", "earlier", iso(time.time() - 3600)))
    head.record = record
    results: list[object] = []
    original = limit_watch.cancel_continuation

    async def watched(*args, **options):
        results.append(await original(*args, **options))
        return results[-1]
    monkeypatch.setattr(limit_watch, "cancel_continuation", watched)
    monkeypatch.setattr(limit_watch, "CANCEL_WAIT_SEC", 1.0)

    def limit() -> None:
        now = iso(time.time())
        _write(record, message_row("q", None, "user", "the question", now), limit_stop_row("lim", "q", now),
               limit_notice_row("note", "lim", now, BOOKED))
    head.after_typing = limit
    head.after_escape = lambda: asyncio.get_running_loop().call_later(
        0.2, _write, record, limit_notice_row("c", "note", iso(time.time()), CANCELLED))

    async def scenario() -> None:
        stream = await ask_turn.ask_stream(TAB, "hello", timeout_sec=30)

        async def read() -> None:
            async for _ in stream.events:
                pass
        reading = asyncio.ensure_future(read())
        await asyncio.sleep(0.1)                     # the limit is seen and the Escape is in; the cancelling is awaited
        assert head.keys == ["Escape"]
        reading.cancel()                             # what a closing response does to its iterator ...
        await asyncio.wait({reading})
        stream.caller_left()                         # ... and then says
        for _ in range(100):
            if not turn_waiters._waiters:
                break
            await asyncio.sleep(0.02)
    run(asyncio.wait_for(scenario(), 5))
    assert results == [True] and head.keys == ["Escape"]
