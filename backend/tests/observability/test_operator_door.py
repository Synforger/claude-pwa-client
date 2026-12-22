"""Every route says who calls it, an operator's door without a credential is logged, and a door the operator alone
uses tells the operator when a program on this machine calls it. Nothing is refused."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml
from fastapi import FastAPI, WebSocket
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient
from starlette.routing import Mount, WebSocketRoute

from backend._generated.http_endpoints import PROGRAM_HEADER, PROGRAM_NAMES
from backend.observability import operator_door
from backend.observability.operator_door import (
    ALERT_PROGRAMS_BY_KEY,
    CALLER_BY_KEY,
    OperatorDoorMiddleware,
    door_key,
)
from backend.observability.operator_door_alert import PUSH_TITLE, OperatorDoorAlert
from backend.observability.operator_door_alert_log import OperatorDoorAlertLog

LINE = "operator door without credential:"
SEND = "/pty/{session_id}/send"
REPO_ROOT = Path(__file__).resolve().parents[3]
# The doors that tell the operator, as `contracts/schema/*.yaml` marks them with `alert_from_program`.
WATCHED_DOORS = {
    ("main", "POST", "/pty/{}/send"), ("main", "POST", "/pty/{}/send-with-files"),
    ("main", "POST", "/pty/{}/send-raw-key"), ("main", "POST", "/pty/{}/permission/answer"), ("main", "WS", "/ws/pty/{}"),
    ("main", "POST", "/tickets/{}/answer"), ("main", "POST", "/tickets/{}/overturn"),
    ("main", "POST", "/deck/operator/answer"), ("main", "POST", "/deck/operator/proposals/{}/{}/decide"),
    ("main", "POST", "/deck/operator/peers/{}/decide"),
}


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


def test_the_apps_keep_the_middleware_and_the_order_the_backend_serves_them_with():
    from backend.main import app
    from backend.tests.conftest import assembled_page_app

    # The first is the outermost: the count of requests sees every one, the operator's door sits just inside it.
    assert [one.cls.__name__ for one in app.user_middleware] == [
        "RequestOriginMiddleware", "OperatorDoorMiddleware", "JsonGzipMiddleware", "ServerTimingMiddleware",
        "CorrelationMiddleware"]
    assert [one.cls.__name__ for one in assembled_page_app().user_middleware] == [
        "RequestOriginMiddleware", "OperatorDoorMiddleware"]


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


class _Told:
    """What the operator was told: the pushes sent (as a fake takes them) and the file of examples, in a folder of the test."""

    def __init__(self, folder: Path) -> None:
        self.pushes: list[tuple[str, str]] = []
        self.is_push_broken = False
        self.log = OperatorDoorAlertLog(folder)

    async def push(self, message: str, title: str) -> None:
        if self.is_push_broken:
            raise RuntimeError("the push service is down")
        self.pushes.append((title, message))

    def alert(self, clock: _Clock) -> OperatorDoorAlert:
        self._alert = OperatorDoorAlert(log=self.log, send_push=self.push, clock=clock,
                                        now=lambda: datetime(2026, 12, 23, 1, 2, 3, tzinfo=timezone.utc))
        return self._alert

    def settle(self, client: TestClient) -> None:
        """Wait for the telling that a request began in the background (the client is open as a context)."""
        client.portal.call(self._alert.wait_for_pending)

    def examples(self) -> list[dict]:
        return [json.loads(line) for line in self.log.path.read_text().splitlines()] if self.log.path.exists() else []


@pytest.fixture
def told(tmp_path) -> _Told:
    return _Told(tmp_path)


def _client(clock: _Clock, told: _Told, host: str = "127.0.0.1") -> TestClient:
    """An app with a few doors of the ledger, an operator's, an agent's and one of both."""
    app = FastAPI()

    @app.post(SEND)
    @app.post("/pty/{session_id}/permission/answer")
    @app.delete("/sessions/{session_id}")
    @app.post("/hooks/event")
    @app.get("/sessions")
    @app.get("/healthz")
    def door(session_id: str = "") -> dict:
        return {"ok": True}

    @app.websocket("/ws/pty/{session_id}")
    async def socket(websocket: WebSocket, session_id: str) -> None:
        await websocket.accept()
        await websocket.close()

    app.add_middleware(OperatorDoorMiddleware, app_name="main", clock=clock, alert=told.alert(clock))
    return TestClient(app, client=(host, 50000))


def _lines(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.getMessage().startswith(LINE)]


@pytest.fixture(autouse=True)
def _info(caplog):
    caplog.set_level(logging.INFO, logger=operator_door.__name__)


def test_an_operator_door_without_a_credential_goes_on_and_is_logged_once_in_ten_minutes(caplog, told):
    clock = _Clock()
    with _client(clock, told) as client:
        for sid in ("ses_secret", "ses_other"):
            assert client.post(f"/pty/{sid}/send?q=hidden", headers={"user-agent": "a" * 100}).json() == {"ok": True}
        assert _lines(caplog) == [f"{LINE} method=POST path={SEND} ua={'a' * 80} from=loopback"]

        client.post("/pty/ses_secret/send", headers={"user-agent": "another"})
        clock.now = operator_door.REPEAT_SEC
        client.post("/pty/ses_secret/send", headers={"user-agent": "another"})
        told.settle(client)
    assert len(_lines(caplog)) == 3


def test_a_credential_and_the_doors_of_the_agents_leave_nothing(caplog, told):
    client = _client(_Clock(), told, host="100.64.0.7")
    assert client.post("/pty/ses_1/send", headers={"authorization": "anything"}).status_code == 200
    assert client.post("/hooks/event").status_code == 200
    assert client.get("/sessions").status_code == 200
    assert client.get("/nowhere").status_code == 404
    assert _lines(caplog) == []


def test_a_websocket_is_logged_when_it_opens(caplog, told):
    with _client(_Clock(), told, host="100.64.0.7").websocket_connect("/ws/pty/ses_1"):
        pass
    assert _lines(caplog) == [f"{LINE} method=WS path=/ws/pty/{{session_id}} ua=testclient from=tailnet"]


def test_another_address_is_named_other(caplog, told):
    _client(_Clock(), told, host="192.0.2.1").post("/pty/ses_1/send")
    assert _lines(caplog)[0].endswith("from=other")


# --- the operator is told of a program on this machine at a door that only the operator uses ---


def test_a_program_on_this_machine_at_a_watched_door_tells_the_operator_once_in_ten_minutes(told):
    clock = _Clock()
    with _client(clock, told) as client:
        assert client.post("/pty/ses_secret/send?q=hidden", headers={"user-agent": "x" * 100}).json() == {"ok": True}
        told.settle(client)
        assert told.pushes == [(PUSH_TITLE, f"POST {SEND} / {'x' * 80} / 01:02:03")]
        assert told.examples() == [{"time": "2026-12-23T01:02:03+00:00", "method": "POST", "door": SEND,
                                    "user_agent": "x" * 80, "from": "loopback"}]

        # the same door and User-Agent again, and the same door from a User-Agent that is another one
        client.post("/pty/ses_other/send", headers={"user-agent": "x" * 100})
        told.settle(client)
        assert len(told.pushes) == len(told.examples()) == 1
        client.post("/pty/ses_other/send", headers={"user-agent": "another"})
        clock.now = operator_door.REPEAT_SEC
        client.post("/pty/ses_other/send", headers={"user-agent": "x" * 100})
        told.settle(client)
        assert len(told.pushes) == len(told.examples()) == 3


def test_the_call_goes_on_and_nothing_secret_is_kept(told):
    with _client(_Clock(), told) as client:
        answer = client.post("/pty/ses_secret/send", json={"text": "body-text"},
                             headers={"authorization": "token-secret", "cookie": "cookie-secret"})
        told.settle(client)
    assert answer.json() == {"ok": True}
    # a credential does not silence it, and the push and the file hold neither a header's value nor the body nor the path
    kept = json.dumps([told.pushes, told.examples()])
    assert len(told.pushes) == 1
    assert not any(word in kept for word in ("token-secret", "cookie-secret", "body-text", "ses_secret"))


def test_a_websocket_to_a_watched_door_tells_the_operator_when_it_opens(told):
    with _client(_Clock(), told) as client:
        with client.websocket_connect("/ws/pty/ses_1", headers={"user-agent": "socket-program"}):
            pass
        told.settle(client)
    assert told.pushes == [(PUSH_TITLE, "WS /ws/pty/{session_id} / socket-program / 01:02:03")]


def test_a_call_that_tailscale_serve_handed_on_tells_nobody(told):
    # `tailscale serve` hands a request on from this machine's own address and marks it with these headers.
    handed_on = {"x-forwarded-for": "100.64.0.9", "x-forwarded-host": "client.tailnet.ts.net"}
    with _client(_Clock(), told) as client:
        client.post("/pty/ses_1/send", headers=handed_on)
        told.settle(client)
    assert told.pushes == [] and told.examples() == []


@pytest.mark.parametrize("host", ["100.64.0.7", "fd7a:115c:a1e0::7", "192.0.2.1"])
def test_a_call_from_another_address_tells_nobody(told, host):
    with _client(_Clock(), told, host=host) as client:
        client.post("/pty/ses_1/send")
        told.settle(client)
    assert told.pushes == [] and told.examples() == []


def test_a_program_that_the_door_declares_tells_nobody_and_another_name_does_not_silence_it(told):
    sender = PROGRAM_NAMES[0]
    assert sender in ALERT_PROGRAMS_BY_KEY[("main", "POST", "/pty/{}/send")]
    assert ALERT_PROGRAMS_BY_KEY[("main", "POST", "/pty/{}/permission/answer")] == ()
    with _client(_Clock(), told) as client:
        client.post("/pty/ses_1/send", headers={PROGRAM_HEADER: sender})
        told.settle(client)
        assert told.pushes == [] and told.examples() == []

        client.post("/pty/ses_1/send", headers={PROGRAM_HEADER: "nobody-lists-this"})
        client.post("/pty/ses_1/permission/answer", headers={PROGRAM_HEADER: sender})
        told.settle(client)
    assert [push[1].split(" / ")[0] for push in told.pushes] == [f"POST {SEND}", "POST /pty/{session_id}/permission/answer"]


def test_a_door_that_is_not_watched_tells_nobody(told):
    for door in (("main", "DELETE", "/sessions/{}"), ("main", "GET", "/healthz")):
        assert door not in ALERT_PROGRAMS_BY_KEY
    with _client(_Clock(), told) as client:
        assert client.delete("/sessions/ses_1").status_code == 200
        assert client.get("/healthz").status_code == 200
        assert client.get("/sessions").status_code == 200
        assert client.post("/hooks/event").status_code == 200
        told.settle(client)
    assert told.pushes == [] and told.examples() == []


def test_a_push_that_fails_does_not_fail_the_call_and_the_example_is_kept(told, caplog):
    told.is_push_broken = True
    with _client(_Clock(), told) as client:
        assert client.post("/pty/ses_1/send").json() == {"ok": True}
        told.settle(client)
    assert len(told.examples()) == 1
    assert "the push was not sent" in caplog.text


def test_the_ledger_marks_these_doors_and_no_others():
    assert set(ALERT_PROGRAMS_BY_KEY) == WATCHED_DOORS
    assert all(CALLER_BY_KEY[door] == "operator" for door in WATCHED_DOORS)


def test_every_declared_program_is_listed_and_names_itself_in_its_file():
    ledger = yaml.safe_load((REPO_ROOT / "contracts/schema/http-endpoints.yaml").read_text(encoding="utf-8"))
    assert set(ledger["programs"]) == set(PROGRAM_NAMES) == {name for declared in ALERT_PROGRAMS_BY_KEY.values()
                                                             for name in declared}
    assert ledger["program_header"].lower() == PROGRAM_HEADER
    for name, program in ledger["programs"].items():
        source = (REPO_ROOT / program["file"]).read_text(encoding="utf-8")
        assert f'"{name}"' in source or f"'{name}'" in source, f"{program['file']} does not name itself {name}"
