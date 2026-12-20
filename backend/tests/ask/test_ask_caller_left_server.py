"""A caller that closes its socket has its question stopped, on a real server (`backend/routes/ask.py`,
`backend/ask/caller_watching_response.py`). The door runs under uvicorn on a port of its own, and the test is a raw socket
that sends the form and closes: what an `aclose()` of the iterator, or a made-up connection, would not go through is the
cancellation the server puts on a response whose client left. The tab, its keys and its record are made up."""
from __future__ import annotations

import asyncio
import socket
import threading
import time
from urllib.parse import urlencode

import pytest
import uvicorn
from fastapi import FastAPI

import backend.routes.ask as ask_routes
import backend.terminal.routes as terminal_routes
from backend.ask import ask_turn, limit_watch, screen_watch, turn_waiters
from backend.tests.ask.conftest import TAB


@pytest.fixture(autouse=True)
def running(monkeypatch):
    monkeypatch.setattr(turn_waiters, "_stopping", False)


@pytest.fixture
def door(head, monkeypatch):
    """The ask door served by uvicorn in a thread; yields a function that sends a form and gives back the open socket. The
    tab does not answer by itself, and its Escape takes 0.2 seconds to be cleared (= what `_stop` leaves to wait for)."""
    head.answers = False
    cleared: list[str] = []
    head.cleared = cleared

    def press() -> None:
        async def clearing() -> None:
            await asyncio.sleep(0.2)
            cleared.append("cleared")
        terminal_routes._stop_clears[TAB] = asyncio.get_running_loop().create_task(clearing())
    head.after_escape = press
    monkeypatch.setattr(terminal_routes, "_stop_clears", {})
    monkeypatch.setattr(ask_turn, "CALLER_POLL_SEC", 0.05)
    monkeypatch.setattr(screen_watch, "read_screen", lambda session_id: None)
    monkeypatch.setattr(screen_watch, "read_pasted_counts", lambda session_id: None)
    monkeypatch.setattr(limit_watch, "POLL_SEC", 0.05)
    app = FastAPI()
    app.include_router(ask_routes.router)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning", lifespan="off"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    _until(lambda: server.started)
    port = server.servers[0].sockets[0].getsockname()[1]
    opened: list[socket.socket] = []

    def post(**form) -> socket.socket:
        body = urlencode({"text": "hello", "timeout_sec": "30", **form}).encode()
        sock = socket.create_connection(("127.0.0.1", port))
        sock.sendall(b"POST /sessions/%s/ask HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                     b"Content-Type: application/x-www-form-urlencoded\r\nContent-Length: %d\r\n\r\n%s"
                     % (TAB.encode(), len(body), body))
        opened.append(sock)
        return sock
    yield post
    for sock in opened:
        sock.close()
    server.should_exit = True
    thread.join(10)


def _until(condition, seconds: float = 5.0) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "the condition did not come"
        time.sleep(0.01)


def test_a_streaming_caller_that_closes_its_socket_has_its_turn_stopped_with_one_escape(head, door):
    sock = door(stream="true")
    _until(lambda: head.typed)
    assert head.keys == [] and TAB in turn_waiters._waiters
    sock.close()
    _until(lambda: head.keys == ["Escape"])
    _until(lambda: not turn_waiters._waiters)
    # the wait was held until Escape was taken (= the part an iterator's cleanup would have lost to the cancellation)
    assert head.cleared == ["cleared"] and head.keys == ["Escape"]


def test_a_caller_of_the_plain_ask_that_closes_its_socket_has_its_turn_stopped_with_one_escape(head, door):
    sock = door()
    _until(lambda: head.typed)
    sock.close()
    _until(lambda: not turn_waiters._waiters)
    assert head.keys == ["Escape"] and head.cleared == ["cleared"]


@pytest.mark.parametrize("stream", ["true", "false"])
def test_a_caller_that_closes_its_socket_while_the_tab_is_prepared_has_nothing_typed(head, door, monkeypatch, stream):
    async def wake(session_id: str) -> bool:
        await asyncio.Event().wait()
        return True
    monkeypatch.setattr(ask_turn, "wake_tab", wake)
    sock = door(stream=stream)
    _until(lambda: TAB in turn_waiters._waiters)
    sock.close()
    _until(lambda: not turn_waiters._waiters)
    assert head.typed == [] and head.keys == []


def test_the_tab_takes_the_next_question_after_the_caller_that_left(head, door):
    sock = door(stream="true")
    _until(lambda: head.typed)
    sock.close()
    _until(lambda: not turn_waiters._waiters)
    head.answers = True
    second = door(stream="false")
    second.settimeout(5)
    assert b"200 OK" in second.recv(4096)
    assert [text for text, _ in head.typed] == ["hello", "hello"]
