"""Tests of the origin table when the configuration has it refuse (`request_origin.refuse`)."""
from __future__ import annotations

import json
import logging
import random
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.routing import iter_route_contexts
from starlette.routing import Match, WebSocketRoute

from backend._common import config
from backend.observability import origin_rules, request_origin, served_names
from backend.observability.origin_refusal import REFUSED_CODE
from backend.observability.outside_rules_counter import OutsideRulesCounter
from backend.tests.async_run import run
from backend.tests.observability.test_origin_rules import KNOWN_USES, NAME, PORT, STATUS, facts

PAGE_PORT = 8775
OTHER = "https://other.example"

# Every GET and WebSocket of the two apps, by the row that holds it. A new one is put here by what it does.
READS = frozenset("""
main /openapi.json
main /docs
main /docs/oauth2-redirect
main /redoc
main /healthz
main /agent-messages/tabs
main /agent-messages/peer-said/{message_id}
main /agent-messages/local-tabs
main /agent-messages/peers
main /agent-messages/usage-cost
main /usage-cost
main /sessions
main /sessions/overview
main /agents
main /accounts
main /sessions/{session_id}/children
main /tiers/closed
main /sessions/{session_id}/child-account
main /sessions/{session_id}/ide
main /ide/windows/{window}/talker
main /calendar/events
main /capacity
main /machine-load
main /device/catalog
main /device/screen/settings
main /device/screen
main /device/boards
main /device/boards/{name}
main /extensions
main /favorites
main /file
main /file/raw
main /file/resolve
main /file/open
main /file/view/{path:path}
main /task-output
main /task-transcript
main /tab-status
main /files/tree
main /jsonl/history/{session_id}
main /sessions/{session_id}/note
main /page-url
main /backend/restartable
main /settings
main /push/vapid-public-key
main /sessions/{session_id}/subagents
main /sessions/{session_id}/workflows/{run_id}/agents
main /sessions/{session_id}/subagents/{agent_id}/transcript
main /deck/books
main /deck/items
main /deck/items/{book}/{item}
main /deck/items/{book}/{item}/record
main /deck/items/{book}/{item}/totals
main /deck/mine
main /deck/proposals
main /deck/proposals/missing-summary-count
main /deck/merge-map
main /deck/order
main /deck/review
main /deck/marks
main /deck/outlook
main /deck/calendar
main /deck/labels
main /deck/operator/books
main /deck/operator/your-turn
main /deck/operator/changes
main /deck/operator/items
main /deck/operator/items/{book}/{item}/record
main /deck/operator/items/{book}/{item}/questions
main /deck/operator/items/{book}/{item}/timeline
main /deck/operator/view-presets
main /deck/operator/outlook
main /deck/operator/calendar
main /deck/operator/labels
main /tickets
main /tickets/held
main /tickets/relocate-stays
main /tickets/{ticket}
main /tickets/{ticket}/answer
main /agent-messages/deck/decided/{decision_id}
main /agent-messages/deck/relayed/{relay_id}
main /agent-messages/deck/notice-sent/{book}/{notice_id}
main /agent-messages/deck/items
main /agent-messages/deck/export/{book}
main /agent-messages/deck/your-turn
main /agent-messages/tickets
main /agent-messages/tickets/held
main /agent-messages/tickets/{ticket}
main /agent-messages/remote-runs/{run_id}
main /remote-runs/{machine}/{run_id}
main /sessions/{session_id}/voice
main /sessions/{session_id}/voice/engine
main /sessions/{session_id}/voice/turn-model
main /debug/state
main /debug/metrics
main /debug/healthcheck
main /ext/fixture/
main /ext/fixture-page/
page /.store/{page:path}
page /{path:path}
""".strip().splitlines())
ROW_D = frozenset({"main /stream/unified", "main /ide/windows/{window}/actions"})
ROW_C = frozenset({"main /device/ws", "main /ws/pty/{session_id}"})


def _scope(seen: origin_rules.RequestFacts, port: int = PORT, path: str | None = None) -> dict[str, Any]:
    named = ((b"host", seen.host), (b"origin", seen.origin), (b"sec-fetch-site", seen.fetch_site),
             (b"sec-fetch-mode", seen.fetch_mode))
    is_socket = seen.method == origin_rules.WEBSOCKET_METHOD
    return {
        "type": "websocket" if is_socket else "http",
        "method": seen.method,
        "path": seen.template if path is None else path,
        "root_path": "",
        "query_string": b"",
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", port),
        "headers": [(name, value.encode()) for name, value in named if value != origin_rules.NONE_LABEL],
    }


def _configure(monkeypatch: pytest.MonkeyPatch, written: dict) -> None:
    monkeypatch.setattr(config, "_read_config_file", lambda: written)
    config.get_config.cache_clear()


class _Exchange:
    """One request through the middleware: what reached the app, what was read and what was sent."""

    def __init__(self, seen: origin_rules.RequestFacts, *, is_refusing: bool = True, status: dict | None = STATUS,
                 port: int = PORT, app_name: str = "main", path: str | None = None,
                 known: Callable[..., Any] | None = None, extra: tuple[str, ...] = ()) -> None:
        self.app_calls = 0
        self.read_count = 0
        self.sent: list[dict] = []
        self.outside = OutsideRulesCounter()
        self.counter = request_origin.RequestOriginCounter()
        names = served_names.ServedNames()
        if status is not None:
            names.replace(status)
        if known is not None:
            names.known = known
        self._middleware = request_origin.RequestOriginMiddleware(
            self._app, app_name=app_name, counter=self.counter, names=names, outside=self.outside,
            extra_origins=lambda: extra, is_refusing=lambda: is_refusing)
        self._scope = _scope(seen, port, path)
        self.repeat()

    @property
    def is_refused(self) -> bool:
        return not self.app_calls

    def repeat(self) -> None:
        """Send the same request again."""
        run(self._middleware(self._scope, self._receive, self._send))

    async def _app(self, _scope: dict, _receive: Any, send: Any) -> None:
        self.app_calls += 1
        if _scope["type"] == "websocket":
            await send({"type": "websocket.accept"})
        else:
            await send({"type": "http.response.start", "status": 200, "headers": []})

    async def _receive(self) -> dict:
        self.read_count += 1
        return {"type": "http.request"}

    async def _send(self, message: dict) -> None:
        self.sent.append(message)


OUTSIDE = [
    (facts(host="other.example:8765"), "A"),
    (facts(host="(none)"), "A"),
    (facts(host=f"{NAME}:8443"), "A"),
    (facts("OPTIONS", host="other.example"), "A"),
    (facts("POST", origin=OTHER), "B"),
    (facts("POST", origin="null"), "B"),
    (facts("DELETE", site="cross-site"), "B"),
    (facts("POST", origin=f"https://{NAME}:8775"), "B"),
    (facts("POST", host=f"{NAME}:8444", origin=f"https://{NAME}:8444"), "B"),
    (facts("WS", template="/ws/pty/ses_1", origin=OTHER), "C"),
    (facts(template="/stream/unified", origin=OTHER), "D"),
    (facts(template="/stream/unified", site="cross-site"), "D"),
    (facts(template="/stream/unified", site="same-origin", mode="navigate"), "D"),
]


@pytest.mark.parametrize(("seen", "row"), OUTSIDE, ids=lambda _: "outside")
def test_what_is_outside_is_refused_before_the_app(seen, row, caplog):
    caplog.set_level(logging.INFO)
    got = _Exchange(seen)
    assert got.is_refused and got.read_count == 0
    if seen.method == origin_rules.WEBSOCKET_METHOD:
        assert got.sent == [{"type": "websocket.close", "code": 1008}]
    else:
        assert got.sent[0]["status"] == 403
        assert json.loads(got.sent[1]["body"])["detail"]["code"] == REFUSED_CODE
    assert sum(got.counter.counts().values()) == 1
    assert [text for text in caplog.messages if f"outside={row}" in text]


@pytest.mark.parametrize(("seen", "row"), OUTSIDE, ids=lambda _: "outside")
def test_nothing_is_refused_unless_configured(seen, row, caplog):
    caplog.set_level(logging.INFO)
    assert not _Exchange(seen, is_refusing=False).is_refused
    assert [text for text in caplog.messages if f"outside={row}" in text]


@pytest.mark.parametrize("seen", KNOWN_USES, ids=lambda _: "seen")
def test_the_known_uses_pass_when_the_table_refuses(seen):
    assert not _Exchange(seen).is_refused


def test_refusing_is_off_unless_it_is_asked_for():
    async def app(_scope, _receive, send):
        await send({"type": "websocket.accept"})

    names = served_names.ServedNames()
    names.replace(STATUS)
    middleware = request_origin.RequestOriginMiddleware(
        app, app_name="main", names=names, counter=request_origin.RequestOriginCounter(),
        outside=OutsideRulesCounter())
    sent = []

    async def send(message):
        sent.append(message)

    run(middleware(_scope(facts("WS", origin=OTHER)), None, send))
    assert sent == [{"type": "websocket.accept"}]


def test_a_preflight_is_held_to_the_host_only():
    assert not _Exchange(facts("OPTIONS", origin=OTHER, site="cross-site")).is_refused


def test_a_configured_origin_passes_where_it_is_given():
    seen = facts("POST", origin="http://localhost:5173")
    assert not _Exchange(seen, extra=("http://localhost:5173",)).is_refused
    assert _Exchange(seen).is_refused


def test_the_two_apps_do_not_take_each_other_s_origins():
    page = facts("PUT", host=f"{NAME}:8775", origin=f"https://{NAME}:8775")
    assert not _Exchange(page, port=PAGE_PORT, app_name="page").is_refused
    from_main = facts("PUT", host=f"{NAME}:8775", origin=f"https://{NAME}")
    assert _Exchange(from_main, port=PAGE_PORT, app_name="page").is_refused


@pytest.mark.parametrize("status", [None, {}], ids=["never-read", "no-listener"])
@pytest.mark.parametrize(("seen", "is_refused"), [
    (facts(host=NAME), False),
    (facts(host=f"{NAME}:8443"), False),
    (facts("POST", host=NAME, origin=f"https://{NAME}"), False),
    (facts("WS", host=NAME, origin=f"https://{NAME}"), False),
    (facts(host="localhost:8765"), False),
    (facts(host="other.example"), True),
    (facts(host="(malformed)"), True),
    (facts(host="pc.example.ts.net.other.example"), True),
    (facts("POST", host=NAME, origin=OTHER), True),
    (facts("POST", host=NAME, origin=f"https://{NAME}:8775"), True),
    (facts("POST", host="other.example", origin="https://other.example"), True),
    (facts("POST", host=NAME, site="cross-site"), True),
], ids=lambda _: "unread")
def test_while_the_names_are_unread_only_the_tailnet_s_names_are_let_by(status, seen, is_refused):
    assert _Exchange(seen, status=status).is_refused is is_refused


def test_once_read_another_name_of_the_tailnet_is_refused():
    assert _Exchange(facts(host="another.example.ts.net")).is_refused


def test_a_failure_of_the_judgement_lets_requests_by_with_one_warning(caplog):
    def broken(*_args):
        raise RuntimeError("the table broke")

    got = _Exchange(facts("POST", origin=OTHER), known=broken)
    got.repeat()
    assert got.app_calls == 2
    assert len([record for record in caplog.records if record.levelno == logging.WARNING]) == 1


def test_every_header_value_has_a_label():
    chance = random.Random(1)
    values = [bytes([byte]) for byte in range(256)] + [b"", b"a" * 300]
    values += [bytes(chance.randrange(256) for _ in range(chance.randrange(1, 40))) for _ in range(5000)]
    for raw in values:
        for label in (request_origin.host_label, request_origin.origin_label, request_origin.fetch_site_label):
            assert isinstance(label(raw), str)
        assert isinstance(request_origin.fetch_mode_label({"headers": [(b"sec-fetch-mode", raw)]}), str)


@pytest.mark.parametrize("path", [
    "/stream/unified", "/stream/unified\n", "/stream/unified/", "//stream/unified", "/Stream/unified",
    "/stream/unified/ses_1/control", "/stream/unified\r", "/stream/unifie",
])
def test_row_d_holds_the_paths_the_router_gives_that_door(path):
    from backend.routes.unified_stream import router

    route = next(route for route in router.routes if route.path == "/stream/unified" and "GET" in route.methods)
    reaches = route.matches(_scope(facts(), path=path))[0] is Match.FULL
    got = _Exchange(facts(site="cross-site"), path=path)
    assert got.is_refused is reaches


def test_row_d_is_found_below_a_root_path():
    assert origin_rules.table_template("/stream/unified") == "/stream/unified"
    scope = {**_scope(facts(), path="/base/stream/unified"), "root_path": "/base"}
    assert request_origin.table_facts(scope).template == "/stream/unified"


def test_every_get_and_websocket_is_in_the_ledger():
    from backend.main import app
    from backend.routes.files import page_app

    found = set()
    for app_name, one in (("main", app), ("page", page_app)):
        for context in iter_route_contexts(one.routes):
            is_socket = isinstance(context.original_route, WebSocketRoute)
            if is_socket or "GET" in (getattr(context, "methods", None) or ()):
                key = f"{app_name} {context.path}"
                assert is_socket is (key in ROW_C), key
                found.add(key)
    assert found == READS | ROW_C | ROW_D
    assert {f"main {path}" for path in origin_rules.STATE_CHANGING_GETS} == ROW_D


@pytest.mark.parametrize(("written", "is_on", "is_reported"), [
    ({}, False, False),
    ({"request_origin": {}}, False, False),
    ({"request_origin": {"refuse": False}}, False, False),
    ({"request_origin": {"refuse": True}}, True, False),
    ({"request_origin": {"refuse": "true"}}, False, True),
    ({"request_origin": True}, False, True),
])
def test_the_configuration_turns_refusing_on(monkeypatch, caplog, written, is_on, is_reported):
    _configure(monkeypatch, {"agents": {"a": {}}, **written})
    assert config.REQUEST_ORIGIN_REFUSE is is_on
    config.validate_runtime_paths()
    assert any("request_origin" in text for text in caplog.messages) is is_reported


def test_both_apps_follow_the_configuration(monkeypatch):
    from backend.main import app
    from backend.routes.files import page_app

    switches = [one.kwargs["is_refusing"] for served in (app, page_app) for one in served.user_middleware
                if one.cls is request_origin.RequestOriginMiddleware]
    assert len(switches) == 2
    for written in (False, True):
        _configure(monkeypatch, {"request_origin": {"refuse": written}})
        assert [switch() for switch in switches] == [written, written]
