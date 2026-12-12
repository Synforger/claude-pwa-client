"""The doors of `tabs ide` that ask the window something (`routes/ide.py`): a query goes to the window the tab reaches
and its answer comes back to the tab, with a refusal that says why when it does not; the extension's answer door and the
door that names the tab a window talks to; and the limits of a request."""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import backend.routes.ide as ide
from backend._common import state
from backend.ide import query_table, window_table
from backend.ide.hands import HANDS, Hand
from backend.ide.window_table import Place
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs


class _ProbeArgs(HandArgs):
    file: AbsoluteFile


@pytest.fixture(autouse=True)
def no_windows(monkeypatch):
    monkeypatch.setattr(window_table, "_rows", {})
    monkeypatch.setattr(window_table, "_window_of_tab", {})
    monkeypatch.setattr(query_table, "_open", {})
    monkeypatch.setitem(HANDS, "probe", Hand(kind="probe", flow="query", args=_ProbeArgs, wait_sec=0.3))
    ide.accept_streams()


async def _call(door, *args, body: object = None, content_length: int | None = None, **kwargs):
    """Call the door function as the server does, with a request from this machine carrying `body` as JSON. → the
    status and the answer, or for a refusal the status and its `detail`."""
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(content_length or len(raw)).encode())]
    sent = False

    async def receive() -> dict:
        nonlocal sent
        done, sent = sent, True
        return {"type": "http.request", "body": b"" if done else raw, "more_body": False}

    request = Request({"type": "http", "method": "POST", "headers": headers, "client": ("127.0.0.1", 1)}, receive)
    try:
        return 200, await door(*args, request, **kwargs)
    except HTTPException as refused:
        return refused.status_code, {"detail": refused.detail}


def _asking(tab: str = "ses_x", **body) -> asyncio.Task:
    return asyncio.create_task(_call(ide.ask_window_query, tab,
                                     body={"kind": "probe", "args": {"file": "/work/a.py"}, **body}))


async def _answer(window: str, query_id: str, body: object, **kwargs) -> tuple[int, object]:
    return await _call(ide.answer_query, window, query_id, body=body, **kwargs)


def _code(answer: tuple[int, dict]) -> str:
    return answer[1]["detail"]["code"]


def _window_that_tab_reaches(tab: str = "ses_x", window: str = "win-1", protocol: int | None = 2) -> asyncio.Queue:
    actions = window_table.connect(window)
    window_table.save_place(window, Place("app", "/work", None, None, None, protocol))
    window_table.speak(tab, window)
    assert actions.get_nowait() == window_table.TALKER_CHANGED
    return actions


def test_the_answer_of_the_window_comes_back_to_the_tab():
    async def run() -> None:
        actions = _window_that_tab_reaches()
        asking = _asking()
        query = await asyncio.wait_for(actions.get(), 1)
        assert (query.kind, query.args) == ("probe", {"file": "/work/a.py"})
        assert await _answer("win-1", query.id, {"result": {"files": ["/a"]}}) == (200, {"ok": True})
        assert await asking == (200, {"result": {"files": ["/a"]}})

    asyncio.run(run())


@pytest.mark.parametrize(("answer", "status", "code"), [
    ({"error": "unsupported", "message": ""}, 501, "ide_kind_unsupported"),
    ({"error": "failed", "message": "x" * 500}, 502, "ide_query_failed"),
])
def test_a_window_that_cannot_carry_the_query_out_is_told_to_the_tab(answer, status, code):
    async def run() -> None:
        actions = _window_that_tab_reaches()
        asking = _asking()
        query = await asyncio.wait_for(actions.get(), 1)
        await _answer("win-1", query.id, answer)
        refused = await asking
        assert (refused[0], _code(refused)) == (status, code)
        if code == "ide_query_failed":
            assert refused[1]["detail"]["message"] == "x" * ide.FAILURE_MESSAGE_CHARS

    asyncio.run(run())


def test_a_window_that_does_not_answer_in_time_is_a_timeout_is_told_to_stop_and_a_late_answer_is_unknown():
    async def run() -> None:
        actions = _window_that_tab_reaches()
        timed_out = await _asking()
        assert (timed_out[0], _code(timed_out)) == (504, "ide_no_answer")
        query = actions.get_nowait()
        assert actions.get_nowait() == window_table.QueryCancel(query.id)
        late = await _answer("win-1", query.id, {"result": 1})
        assert (late[0], _code(late)) == (404, "ide_query_unknown")

    asyncio.run(run())


def test_a_window_that_leaves_while_the_tab_waits_ends_the_wait_at_once_and_it_is_not_sent_again():
    async def run() -> None:
        actions = _window_that_tab_reaches()
        asking = _asking()
        await asyncio.wait_for(actions.get(), 1)
        window_table.remove("win-1")
        gone = await asyncio.wait_for(asking, 0.2)
        assert (gone[0], _code(gone)) == (409, "ide_window_gone")

    asyncio.run(run())


def test_an_answer_is_taken_only_from_the_window_the_query_went_to_and_only_once():
    async def run() -> None:
        actions = _window_that_tab_reaches()
        asking = _asking()
        query = await asyncio.wait_for(actions.get(), 1)
        elsewhere = await _answer("win-2", query.id, {"result": 1})
        assert (elsewhere[0], _code(elsewhere)) == (404, "ide_query_unknown")
        assert (await _answer("win-1", query.id, {"result": 1}))[0] == 200
        again = await _answer("win-1", query.id, {"result": 2})
        assert (again[0], _code(again)) == (404, "ide_query_unknown")
        assert await asking == (200, {"result": 1})

    asyncio.run(run())


@pytest.mark.parametrize("answer", [
    {}, {"result": 1, "error": "failed"}, {"error": "boom"}, {"error": "failed", "x": 1}, [1], b"not json"])
def test_an_answer_of_the_wrong_shape_is_refused(answer):
    async def run() -> None:
        refused = await _answer("win-1", "q", answer)
        assert (refused[0], _code(refused)) == (400, "ide_bad_args")

    asyncio.run(run())


def test_the_query_goes_to_the_window_in_its_stream_with_its_id():
    async def run() -> None:
        stream = (await ide.stream_window_actions("win-1")).body_iterator
        await anext(stream)
        window_table.save_place("win-1", Place("app", "/work", None, None, None, 2))
        window_table.speak("ses_x", "win-1")
        await anext(stream)
        asking = _asking()
        frame = json.loads((await anext(stream))[len("data: "):])
        assert frame == {"type": "ide-query", "id": frame["id"], "kind": "probe", "args": {"file": "/work/a.py"}}
        await _answer("win-1", frame["id"], {"result": None})
        assert await asking == (200, {"result": None})
        await stream.aclose()

    asyncio.run(run())


def test_the_refusals_of_the_window_are_those_of_the_other_doors():
    async def run() -> None:
        body = {"kind": "probe", "args": {"file": "/a"}}
        refused = await _call(ide.ask_window_query, "ses_x", body=body)
        assert (refused[0], _code(refused)) == (409, "ide_not_from_vscode")
        window_table.speak("ses_x", "win-1")
        refused = await _call(ide.ask_window_query, "ses_x", body=body)
        assert (refused[0], _code(refused)) == (409, "ide_window_gone")

    asyncio.run(run())


@pytest.mark.parametrize(("door", "body", "code"), [
    (ide.ask_window_query, {"kind": "open", "args": {"file": "/a", "start": 1}}, "ide_bad_action"),
    (ide.send_window_action, {"kind": "probe", "args": {"file": "/a"}}, "ide_bad_action"),
    (ide.ask_window_query, {"kind": "nothing", "args": {}}, "ide_bad_action"),
    (ide.ask_window_query, {"args": {}}, "ide_bad_action"),
    (ide.ask_window_query, {"kind": "probe", "args": {"file": "a"}}, "ide_bad_args"),
    (ide.ask_window_query, {"kind": "probe", "args": {"file": "/a", "more": 1}}, "ide_bad_args"),
    (ide.ask_window_query, {"kind": "probe", "args": {"file": "/a"}, "more": 1}, "ide_bad_action"),
    (ide.send_window_action, ["open"], "ide_bad_action"),
    (ide.send_window_action, b"not json", "ide_bad_action"),
])
def test_a_request_that_does_not_name_a_hand_of_the_door_with_the_args_of_its_row_is_refused(door, body, code):
    async def run() -> None:
        refused = await _call(door, "ses_x", body=body)
        assert (refused[0], _code(refused)) == (400, code)

    asyncio.run(run())


@pytest.mark.parametrize("says", [True, False])
def test_a_body_of_more_than_one_megabyte_is_refused_on_both_doors_whether_it_says_its_size_or_not(says):
    async def run() -> None:
        big = json.dumps({"kind": "probe", "args": {"file": "/" + "a" * ide.MAX_BODY_BYTES}}).encode()
        for door in (ide.send_window_action, ide.ask_window_query):
            refused = await _call(door, "ses_x", body=big, content_length=len(big) if says else 1)
            assert (refused[0], _code(refused)) == (413, "ide_too_large")

    asyncio.run(run())


def test_a_window_is_told_which_tab_it_talks_to_when_that_changes_and_only_then():
    first, second = window_table.connect("win-1"), window_table.connect("win-2")
    told = window_table.TALKER_CHANGED

    window_table.speak("ses_x", "win-1")
    assert first.get_nowait() == told and second.empty()
    window_table.speak("ses_x", "win-1")
    assert first.empty()
    window_table.speak("ses_y", "win-1")
    assert first.get_nowait() == told
    window_table.speak("ses_x", "win-2")
    assert second.get_nowait() == told and first.empty()
    window_table.speak("ses_x", None)
    assert second.get_nowait() == told
    window_table.speak("ses_x", "win-2")
    second.get_nowait()
    window_table.forget_tab("ses_x")
    assert second.get_nowait() == told


def test_the_talker_door_names_the_tab_a_window_talks_to_or_none(monkeypatch):
    monkeypatch.setattr(state, "sessions_meta", {"ses_x": SimpleNamespace(title="the tab")})

    async def run() -> None:
        assert await ide.window_talker("win-1") == {"sid": None}
        window_table.connect("win-1")
        window_table.speak("ses_x", "win-1")
        assert await ide.window_talker("win-1") == {"sid": "ses_x", "name": "the tab"}
        window_table.speak("ses_x", None)
        assert await ide.window_talker("win-1") == {"sid": None}
        with pytest.raises(HTTPException) as refused:
            await ide.window_talker("x" * 65)
        assert refused.value.detail["code"] == "ide_bad_window"

    asyncio.run(run())


def test_a_window_holds_four_queries_at_a_time_and_the_fifth_is_busy():
    async def run() -> None:
        actions = _window_that_tab_reaches()
        waiting = [_asking() for _ in range(4)]
        for _ in range(4):
            await asyncio.wait_for(actions.get(), 1)
        busy = await _asking()
        assert (busy[0], _code(busy)) == (429, "ide_busy")
        for task in waiting:
            await task

    asyncio.run(run())


def test_a_query_id_is_long_and_each_one_is_new():
    async def run() -> None:
        actions = _window_that_tab_reaches()
        first, second = _asking(), _asking()
        ids = [(await asyncio.wait_for(actions.get(), 1)).id for _ in range(2)]
        assert len(set(ids)) == 2 and all(len(query_id) >= 22 for query_id in ids)
        await first
        await second

    asyncio.run(run())


@pytest.mark.parametrize("says", [True, False])
def test_an_answer_of_more_than_256_kilobytes_is_refused_whether_it_says_its_size_or_not(says):
    async def run() -> None:
        big = json.dumps({"result": "a" * ide.MAX_ANSWER_BYTES}).encode()
        refused = await _answer("win-1", "q", big, content_length=len(big) if says else 1)
        assert (refused[0], _code(refused)) == (413, "ide_answer_too_large")

    asyncio.run(run())


@pytest.mark.parametrize("protocol", [None, 1])
def test_an_extension_of_the_first_protocol_gets_the_first_three_hands_flat_and_refuses_the_rest(monkeypatch, protocol):
    async def run() -> None:
        actions = _window_that_tab_reaches(protocol=protocol)
        told = await _call(ide.send_window_action, "ses_x", body={"kind": "open", "args": {"file": "/a", "start": 3}})
        assert told == (200, {"ok": True})
        assert actions.get_nowait() == {"kind": "open", "file": "/a", "start": 3, "end": 3, "color": None}
        for door, flow in ((ide.send_window_action, "action"), (ide.ask_window_query, "query")):
            monkeypatch.setitem(HANDS, "second", Hand(kind="second", flow=flow, args=_ProbeArgs))
            refused = await _call(door, "ses_x", body={"kind": "second", "args": {"file": "/a"}})
            assert (refused[0], _code(refused)) == (409, "ide_extension_old")
        assert actions.empty()

    asyncio.run(run())


def test_an_extension_of_the_second_protocol_gets_every_hand_with_its_args():
    async def run() -> None:
        actions = _window_that_tab_reaches(protocol=2)
        await _call(ide.send_window_action, "ses_x", body={"kind": "mark", "args": {"file": "/a", "start": 3, "end": 4}})
        assert actions.get_nowait() == {"kind": "mark", "args": {"file": "/a", "start": 3, "end": 4, "color": "info"}}

    asyncio.run(run())


def test_the_tab_a_window_talks_to_is_decided_by_the_window_the_tab_and_the_stream_together():
    first = window_table.connect("win-1")
    window_table.speak("ses_x", "win-1")
    assert window_table.talking_tab("win-1") == "ses_x"
    window_table.speak("ses_y", "win-1")
    assert window_table.talking_tab("win-1") == "ses_y"
    with pytest.raises(window_table.NoWindow):
        window_table.spoken_window("ses_x")
    window_table.speak("ses_y", "win-2")
    assert window_table.talking_tab("win-1") is None
    window_table.speak("ses_y", "win-1")
    window_table.forget_tab("ses_y")
    assert window_table.talking_tab("win-1") is None
    window_table.speak("ses_y", "win-1")
    window_table.disconnect("win-1", first)
    assert window_table.talking_tab("win-1") is None


def test_the_window_that_loses_the_tab_and_the_one_that_gets_it_are_both_told():
    first, second = window_table.connect("win-1"), window_table.connect("win-2")
    window_table.speak("ses_x", "win-1")
    first.get_nowait()
    window_table.speak("ses_x", "win-2")
    assert first.get_nowait() == window_table.TALKER_CHANGED
    assert second.get_nowait() == window_table.TALKER_CHANGED


def test_the_place_a_window_reports_carries_its_protocol_and_its_last_error_and_a_tab_reads_the_error():
    async def run() -> None:
        window_table.connect("win-1")
        window_table.speak("ses_x", "win-1")
        body = {"name": "app", "folder": "/work", "file": None, "selection": None, "visible": None, "protocol": 2,
                "last_error": {"kind": "diff", "message": "no such file"}}
        assert await ide.put_window_place("win-1", body) == {"ok": True}
        assert window_table.protocol_of("win-1") == 2
        seen = await ide.spoken_window_place("ses_x", _from_here())
        assert seen["last_error"] == {"kind": "diff", "message": "no such file"} and "protocol" not in seen
        for wrong in ({"protocol": 0}, {"protocol": "2"}, {"last_error": {"kind": "diff"}}, {"last_error": 3}):
            with pytest.raises(HTTPException) as refused:
                await ide.put_window_place("win-1", {**body, **wrong})
            assert refused.value.detail["code"] == "ide_bad_place"

    asyncio.run(run())


def _from_here() -> Request:
    return Request({"type": "http", "method": "GET", "headers": [], "client": ("127.0.0.1", 1)})
