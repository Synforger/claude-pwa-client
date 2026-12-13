"""Every route says who calls it, and an operator's door without a credential is logged and lets the request on."""
from __future__ import annotations

import logging

import pytest
from fastapi import FastAPI, WebSocket
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient
from starlette.routing import Mount, WebSocketRoute

from backend.observability import operator_door
from backend.observability.operator_door import CALLER_BY_KEY, OperatorDoorMiddleware, door_key

LINE = "operator door without credential:"
SEND = "/pty/{session_id}/send"


def test_every_route_says_who_calls_it():
    from backend.main import app
    from backend.routes.files import page_app

    missing = []
    for app_name, one in (("main", app), ("page", page_app)):
        for context in iter_route_contexts(one.routes):
            if isinstance(context.original_route, Mount):
                continue
            is_socket = isinstance(context.original_route, WebSocketRoute)
            # HEAD is what a GET route answers besides, so the ledger does not name it.
            for method in ["WS"] if is_socket else set(context.methods) - {"HEAD"}:
                if door_key(app_name, method, context.path) not in CALLER_BY_KEY:
                    missing.append(f"{app_name} {method} {context.path}")
    assert missing == []


@pytest.mark.parametrize(("method", "path"), [
    ("POST", "/pty/{}/send"), ("POST", "/pty/{}/send-raw-key"), ("POST", "/pty/{}/send-with-files"),
    ("POST", "/pty/{}/permission/answer"), ("WS", "/ws/pty/{}"), ("POST", "/deck/operator/answer"),
    ("POST", "/sessions/{}/voice/call"), ("PATCH", "/sessions/{}/voice/call"),
    ("POST", "/sessions/{}/voice/call/volume"), ("POST", "/backend/restart"), ("PUT", "/settings"),
    ("POST", "/accounts/{}/continue"), ("DELETE", "/sessions/{}"), ("POST", "/sessions/{}/restart"),
    ("POST", "/sessions/{}/account"),
])
def test_doors_that_are_the_operators_whoever_calls_them(method, path):
    assert CALLER_BY_KEY[("main", method, path)] == "operator"


def test_both_apps_record():
    from backend.main import app
    from backend.routes.files import page_app

    for served in (app, page_app):
        assert [one.cls for one in served.user_middleware].count(OperatorDoorMiddleware) == 1


def test_the_served_app_logs_the_template_of_its_route(caplog):
    from backend.main import app

    # A User-Agent of its own: the app is one for the whole run, so another test's request must not count against it.
    answer = TestClient(app).get("/sessions/ses_none/note", headers={"user-agent": "test_operator_door"})

    assert answer.status_code == 404
    assert _lines(caplog) == [
        f"{LINE} method=GET path=/sessions/{{session_id}}/note ua=test_operator_door from=loopback"]


class _Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


def _client(clock: _Clock, host: str = "127.0.0.1") -> TestClient:
    """An app with a few doors of the ledger, an operator's, an agent's and one of both."""
    app = FastAPI()

    @app.post(SEND)
    @app.post("/hooks/event")
    @app.get("/sessions")
    def door(session_id: str = "") -> dict:
        return {"ok": True}

    @app.websocket("/ws/pty/{session_id}")
    async def socket(websocket: WebSocket, session_id: str) -> None:
        await websocket.accept()
        await websocket.close()

    app.add_middleware(OperatorDoorMiddleware, app_name="main", clock=clock)
    return TestClient(app, client=(host, 50000))


def _lines(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.getMessage().startswith(LINE)]


@pytest.fixture(autouse=True)
def _info(caplog):
    caplog.set_level(logging.INFO, logger=operator_door.__name__)


def test_an_operator_door_without_a_credential_goes_on_and_is_logged_once_in_ten_minutes(caplog):
    clock = _Clock()
    client = _client(clock)
    for sid in ("ses_secret", "ses_other"):
        assert client.post(f"/pty/{sid}/send?q=hidden", headers={"user-agent": "a" * 100}).json() == {"ok": True}
    assert _lines(caplog) == [f"{LINE} method=POST path={SEND} ua={'a' * 80} from=loopback"]

    client.post("/pty/ses_secret/send", headers={"user-agent": "another"})
    clock.now = operator_door.REPEAT_SEC
    client.post("/pty/ses_secret/send", headers={"user-agent": "another"})
    assert len(_lines(caplog)) == 3


def test_a_credential_and_the_doors_of_the_agents_leave_nothing(caplog):
    client = _client(_Clock())
    assert client.post("/pty/ses_1/send", headers={"authorization": "anything"}).status_code == 200
    assert client.post("/hooks/event").status_code == 200
    assert client.get("/sessions").status_code == 200
    assert client.get("/nowhere").status_code == 404
    assert _lines(caplog) == []


def test_a_websocket_is_logged_when_it_opens(caplog):
    with _client(_Clock(), host="100.64.0.7").websocket_connect("/ws/pty/ses_1"):
        pass
    assert _lines(caplog) == [f"{LINE} method=WS path=/ws/pty/{{session_id}} ua=testclient from=tailnet"]


def test_another_address_is_named_other(caplog):
    _client(_Clock(), host="192.0.2.1").post("/pty/ses_1/send")
    assert _lines(caplog)[0].endswith("from=other")
