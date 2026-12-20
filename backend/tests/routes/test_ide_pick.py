"""The hand `pick` through the doors of `tabs ide` (`routes/ide.py`): the operator's choice, or that they closed the list,
comes back to the tab; a tab that stops waiting closes the list in the window; a window that goes ends the wait. And the
two windows of a change of talker are both told through their streams."""
from __future__ import annotations

import asyncio
import json
from dataclasses import replace

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import backend.routes.ide as ide
from backend.ide import query_table, window_table
from backend.ide.hands import HANDS
from backend.ide.window_table import Place

PICK = {"kind": "pick", "args": {"title": "which", "options": ["a", "b"], "multi": False}}


@pytest.fixture(autouse=True)
def no_windows(monkeypatch):
    monkeypatch.setattr(window_table, "_rows", {})
    monkeypatch.setattr(window_table, "_window_of_tab", {})
    monkeypatch.setattr(query_table, "_open", {})
    # The operator's real wait is 100 s: a short one shows what happens when it runs out.
    monkeypatch.setitem(HANDS, "pick", replace(HANDS["pick"], wait_sec=0.3))
    ide.accept_streams()


async def _call(door, *args, body: object):
    raw = json.dumps(body).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(raw)).encode())]
    sent = False

    async def receive() -> dict:
        nonlocal sent
        done, sent = sent, True
        return {"type": "http.request", "body": b"" if done else raw, "more_body": False}

    request = Request({"type": "http", "method": "POST", "headers": headers, "client": ("127.0.0.1", 1)}, receive)
    try:
        return 200, await door(*args, request)
    except HTTPException as refused:
        return refused.status_code, {"detail": refused.detail}


def _window_that_tab_reaches(tab: str = "ses_x", window: str = "win-1") -> asyncio.Queue:
    actions = window_table.connect(window)
    window_table.save_place(window, Place("app", "/work", None, None, None, 2))
    window_table.speak(tab, window)
    assert actions.get_nowait() == window_table.TALKER_CHANGED
    return actions


def _data(frame: str) -> dict:
    return json.loads(frame[len("data: "):])


@pytest.mark.parametrize("picked", [["a"], ["a", "b"], [], None])
def test_what_the_operator_chose_or_that_they_closed_the_list_comes_back_to_the_tab(picked):
    async def run() -> None:
        actions = _window_that_tab_reaches()
        asking = asyncio.create_task(_call(ide.ask_window_query, "ses_x", body=PICK))
        query = await asyncio.wait_for(actions.get(), 1)
        assert (query.kind, query.args) == ("pick", PICK["args"])
        answered = await _call_answer("win-1", query.id, {"result": {"picked": picked}})
        assert answered == (200, {"ok": True})
        assert await asking == (200, {"result": {"picked": picked}})

    asyncio.run(run())


async def _call_answer(window: str, query_id: str, body: object):
    return await _call(lambda w, q, request: ide.answer_query(w, q, request), window, query_id, body=body)


def test_a_tab_that_stops_waiting_closes_the_list_in_the_window_and_a_late_choice_is_unknown():
    async def run() -> None:
        actions = _window_that_tab_reaches()
        timed_out = await _call(ide.ask_window_query, "ses_x", body=PICK)
        assert (timed_out[0], timed_out[1]["detail"]["code"]) == (504, "ide_no_answer")
        query = actions.get_nowait()
        assert actions.get_nowait() == window_table.QueryCancel(query.id)
        late = await _call_answer("win-1", query.id, {"result": {"picked": ["a"]}})
        assert (late[0], late[1]["detail"]["code"]) == (404, "ide_query_unknown")

    asyncio.run(run())


def test_a_window_that_goes_while_the_operator_chooses_ends_the_wait_at_once():
    async def run() -> None:
        actions = _window_that_tab_reaches()
        asking = asyncio.create_task(_call(ide.ask_window_query, "ses_x", body=PICK))
        await asyncio.wait_for(actions.get(), 1)
        window_table.remove("win-1")
        gone = await asyncio.wait_for(asking, 0.2)
        assert (gone[0], gone[1]["detail"]["code"]) == (409, "ide_window_gone")

    asyncio.run(run())


def test_a_tab_whose_window_does_not_reach_it_any_more_is_refused_before_anything_is_asked():
    async def run() -> None:
        actions = _window_that_tab_reaches()
        window_table.speak("ses_x", None)
        refused = await _call(ide.ask_window_query, "ses_x", body=PICK)
        assert (refused[0], refused[1]["detail"]["code"]) == (409, "ide_not_from_vscode")
        assert actions.get_nowait() == window_table.TALKER_CHANGED
        assert actions.empty()

    asyncio.run(run())


def test_the_window_that_loses_the_tab_and_the_one_that_gets_it_are_both_told_in_their_streams(monkeypatch):
    monkeypatch.setattr(ide, "PING_SEC", 0.5)

    async def run() -> None:
        first = (await ide.stream_window_actions("win-1")).body_iterator
        second = (await ide.stream_window_actions("win-2")).body_iterator
        assert _data(await anext(first)) == {"type": "ping"}
        assert _data(await anext(second)) == {"type": "ping"}
        talker = {"type": "ide-action", "kind": "talker", "args": {}}

        window_table.speak("ses_x", "win-1")
        assert _data(await anext(first)) == talker

        window_table.speak("ses_x", "win-2")
        assert _data(await anext(first)) == talker
        assert _data(await anext(second)) == talker
        assert window_table.talking_tab("win-1") is None
        assert window_table.talking_tab("win-2") == "ses_x"

        window_table.speak("ses_x", "win-2")
        assert _data(await anext(second)) == {"type": "ping"}

        await first.aclose()
        await second.aclose()

    asyncio.run(run())
