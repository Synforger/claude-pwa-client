"""The doors of the link to VS Code (`routes/ide.py`): the extension reports a window's place, takes its actions over
a stream and says when the window closes; a program on this machine reads the window its tab was spoken to from and
sends it actions, and is refused with a code that says why."""
from __future__ import annotations

import asyncio
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.routes.ide as ide
from backend.ide import window_table

PLACE = {"name": "app", "folder": "/work/app", "file": "/work/app/a.py", "selection": {"start": 3, "end": 5},
         "visible": {"start": 1, "end": 40}}


@pytest.fixture(autouse=True)
def no_windows(monkeypatch):
    monkeypatch.setattr(window_table, "_rows", {})
    monkeypatch.setattr(window_table, "_window_of_tab", {})
    ide.accept_streams()
    yield
    ide.accept_streams()


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(ide.router)
    return TestClient(app)


def _code(response) -> str:
    return response.json()["detail"]["code"]


def _data(frame: str) -> dict:
    assert frame.startswith("data: ") and frame.endswith("\n\n") and frame.count("\n") == 2
    return json.loads(frame[len("data: "):])


def _act(client: TestClient, tab: str = "ses_x", kind: str = "open", **args):
    """`tabs ide` asks for the hand `kind` with `args`: a JSON body."""
    return client.post(f"/sessions/{tab}/ide/actions",
                       json={"kind": kind, "args": {"file": "/work/app/a.py", "start": 7, **args}})


def test_a_tab_spoken_to_from_a_connected_window_reads_its_place(client):
    assert client.put("/ide/windows/win-1/place", json=PLACE).json() == {"ok": True}
    window_table.connect("win-1")
    window_table.speak("ses_x", "win-1")
    seen = client.get("/sessions/ses_x/ide").json()
    assert seen.pop("at") > 0
    assert seen == {"window": "win-1", **PLACE, "preview": False}


def test_a_window_with_no_folder_and_no_file_is_taken(client):
    nothing = {"name": "", "folder": "", "file": None, "selection": None, "visible": None}
    assert client.put("/ide/windows/win-1/place", json=nothing).status_code == 200


def test_a_preview_is_kept_and_read_back_and_a_place_without_it_is_no_preview(client):
    client.put("/ide/windows/win-1/place", json={**PLACE, "selection": None, "visible": None, "preview": True})
    window_table.connect("win-1")
    window_table.speak("ses_x", "win-1")
    assert client.get("/sessions/ses_x/ide").json()["preview"] is True
    client.put("/ide/windows/win-1/place", json=PLACE)
    assert client.get("/sessions/ses_x/ide").json()["preview"] is False


@pytest.mark.parametrize("change", [
    {"preview": "yes"}, {"preview": 1},
    {"name": None}, {"folder": None}, {"file": "a.py"}, {"selection": {"start": 0, "end": 1}},
    {"selection": {"start": 5, "end": 3}}, {"visible": {"start": 1}}, {"visible": [1, 2]},
])
def test_a_place_of_the_wrong_shape_is_refused(client, change):
    response = client.put("/ide/windows/win-1/place", json={**PLACE, **change})
    assert (response.status_code, _code(response)) == (400, "ide_bad_place")


def test_a_window_id_of_the_wrong_shape_is_refused(client):
    response = client.put(f"/ide/windows/{'x' * 65}/place", json=PLACE)
    assert (response.status_code, _code(response)) == (400, "ide_bad_window")


def test_both_doors_of_a_tab_refuse_with_the_reason(client):
    for refused in (client.get("/sessions/ses_x/ide"), _act(client)):
        assert (refused.status_code, _code(refused)) == (409, "ide_not_from_vscode")
    window_table.speak("ses_x", "win-1")
    for refused in (client.get("/sessions/ses_x/ide"), _act(client)):
        assert (refused.status_code, _code(refused)) == (409, "ide_window_gone")


def test_the_doors_of_a_tab_take_only_programs_on_this_machine(client):
    handed_on = {"x-forwarded-for": "100.64.0.9"}
    for response in (
        client.get("/sessions/ses_x/ide", headers=handed_on),
        client.post("/sessions/ses_x/ide/actions", json={"kind": "clear", "args": {"file": "/a"}}, headers=handed_on),
    ):
        assert (response.status_code, _code(response)) == (403, "ide_local_only")


@pytest.mark.parametrize(("kind", "args", "sent"), [
    ("open", {"start": 7}, {"kind": "open", "start": 7, "end": 7, "color": None}),
    ("mark", {"start": 3, "end": 5}, {"kind": "mark", "start": 3, "end": 5, "color": "info"}),
    ("mark", {"start": 3, "end": 5, "color": "warn"}, {"kind": "mark", "start": 3, "end": 5, "color": "warn"}),
    ("clear", {}, {"kind": "clear", "start": None, "end": None, "color": None}),
])
def test_an_action_reaches_the_window_in_the_stream(client, kind, args, sent):
    actions = window_table.connect("win-1")
    window_table.speak("ses_x", "win-1")
    assert actions.get_nowait() == window_table.TALKER_CHANGED
    response = client.post("/sessions/ses_x/ide/actions",
                           json={"kind": kind, "args": {"file": "/work/app/a.py", **args}})
    assert response.json() == {"ok": True}
    assert actions.get_nowait() == {"file": "/work/app/a.py", **sent}


@pytest.mark.parametrize(("kind", "args", "code"), [
    ("delete", {}, "ide_bad_action"), ("open", {"file": "a.py"}, "ide_bad_args"),
    ("open", {"start": 0}, "ide_bad_args"), ("mark", {"start": 5, "end": 3}, "ide_bad_args"),
    ("mark", {"start": 5}, "ide_bad_args"), ("mark", {"start": 3, "end": 5, "color": "red"}, "ide_bad_args"),
])
def test_an_action_of_the_wrong_shape_is_refused_and_not_sent(client, kind, args, code):
    actions = window_table.connect("win-1")
    window_table.speak("ses_x", "win-1")
    assert actions.get_nowait() == window_table.TALKER_CHANGED
    response = _act(client, kind=kind, **args)
    assert (response.status_code, _code(response)) == (400, code)
    assert actions.empty()


def test_the_stream_pings_at_once_then_carries_actions_and_the_window_lives_while_it_is_open(monkeypatch):
    monkeypatch.setattr(ide, "PING_SEC", 0.01)

    async def run() -> None:
        response = await ide.stream_window_actions("win-1")
        assert response.media_type == "text/event-stream"
        stream = response.body_iterator
        assert _data(await anext(stream)) == {"type": "ping"}
        window_table.speak("ses_x", "win-1")
        assert _data(await anext(stream)) == {"type": "ide-action", "kind": "talker", "args": {}}
        assert window_table.spoken_window("ses_x").window == "win-1"
        window_table.send_action("ses_x", {"kind": "mark", "file": "/a.py", "start": 3, "end": 5, "color": "warn"})
        assert _data(await anext(stream)) == {
            "type": "ide-action", "kind": "mark", "file": "/a.py", "start": 3, "end": 5, "color": "warn"}
        assert _data(await anext(stream)) == {"type": "ping"}
        await stream.aclose()
        with pytest.raises(window_table.NoWindow):
            window_table.spoken_window("ses_x")

    asyncio.run(run())


def test_a_window_that_connects_again_keeps_its_new_stream_when_the_old_one_ends():
    async def run() -> None:
        old = (await ide.stream_window_actions("win-1")).body_iterator
        await anext(old)
        new = (await ide.stream_window_actions("win-1")).body_iterator
        await anext(new)
        assert [frame async for frame in old] == []
        window_table.speak("ses_x", "win-1")
        assert window_table.spoken_window("ses_x").window == "win-1"
        await new.aclose()

    asyncio.run(run())


@pytest.mark.parametrize("end", ["the window closes", "the backend stops"])
def test_the_stream_ends_by_itself(client, end):
    async def run() -> None:
        stream = (await ide.stream_window_actions("win-1")).body_iterator
        await anext(stream)
        if end == "the window closes":
            assert await ide.close_window("win-1") == {"ok": True}
        else:
            ide.end_streams()
        assert [frame async for frame in stream] == []

    asyncio.run(run())


def test_a_stream_opened_while_the_backend_stops_ends_at_once():
    async def run() -> None:
        ide.end_streams()
        assert [frame async for frame in (await ide.stream_window_actions("win-1")).body_iterator] == []

    asyncio.run(run())
