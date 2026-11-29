"""`GET /tab-status` (= `backend/routes/tab_status.py`): its answer keeps the contract, counts only the asking tab's
children, names no ticket the tab may not read, and answers this machine only."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.routes.tab_status as tab_status_routes
import backend.tab_status.child_facts as child_facts
from backend._common.state import SessionDef
from backend._generated import http_endpoints as declared
from backend.cli.tab_status import operator_line
from backend.tests.async_run import run
from backend.tests.tickets.samples import outside_ticket, waiting_ticket
from backend.tests.tickets.samples import ticket_env  # noqa: F401
from backend.tickets import ticket_service


def _client(address: str | None = None) -> TestClient:
    app = FastAPI()
    app.include_router(tab_status_routes.router)
    return TestClient(app, client=(address, 50000)) if address else TestClient(app)


@pytest.fixture
def children(ticket_env, isolated_state, monkeypatch):
    """`ses_b` and `ses_c` are children of `ses_a`; neither has a conversation record."""
    for tab in ("ses_b", "ses_c"):
        isolated_state.sessions_meta[tab] = SessionDef(id=tab, agent_id="agent_a", title=tab, created_at=0,
                                                       parent_id="ses_a", child=True)
    monkeypatch.setattr(child_facts.jsonl_watcher, "get_jsonl_for", lambda _tab: None)


def test_the_answer_keeps_the_declared_shape_and_counts_the_tabs_own_tickets_and_children(children):
    outside_ticket()
    response = _client().get("/tab-status", params={"tab": "ses_a"})
    assert response.status_code == 200
    answer = declared.GetTabStatusResponse.model_validate(response.json())
    assert (answer.tickets["held"], answer.children["count"], answer.children["without_record"]) == (1, 2, 2)
    assert _client().get("/tab-status", params={"tab": "ses_b"}).json()["children"]["count"] == 0


def _secret_ticket() -> str:
    ticket = run(ticket_service.open_ticket("ses_b", "SECRET title", "Request", operator_said=False))["id"]
    run(ticket_service.ask("ses_b", ticket, "decide", "Go?", None, due="2099-12-31"))
    return ticket


def _asked_by_c() -> dict:
    response = _client().get("/tab-status", params={"tab": "ses_c"})
    declared.GetTabStatusResponse.model_validate(response.json())
    return response.json()["operator_tickets"]


def test_the_line_on_the_tickets_that_wait_for_the_operator(children, ticket_env):
    ticket_env.guard.use("read", read={"refuse_containing": "SECRET"})
    assert operator_line(_asked_by_c()) == "operator_tickets: 0"
    secret = _secret_ticket()
    answer = _asked_by_c()
    assert operator_line(answer) == "operator_tickets: 1 (境界の外 1 枚)"
    assert secret not in str(answer) and "notes" not in str(answer) and "SECRET" not in str(answer)
    plain = waiting_ticket()
    mixed = _asked_by_c()
    assert operator_line(mixed) == f"operator_tickets: 2 (一番古い {plain}・client work・0 時間 0 分・境界の外 1 枚)"
    assert secret not in str(mixed) and "notes" not in str(mixed)


def test_only_a_program_on_this_machine_may_ask_and_the_tab_must_exist(children):
    far = _client("100.64.0.7").get("/tab-status", params={"tab": "ses_a"})
    assert (far.status_code, far.json()["detail"]["code"]) == (403, "tab_status_local_only")
    unknown = _client().get("/tab-status", params={"tab": "ses_x"})
    assert (unknown.status_code, unknown.json()["detail"]["code"]) == (404, "session_not_found")
