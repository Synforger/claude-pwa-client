"""`GET /tab-status` (= `backend/routes/tab_status.py`): its answer keeps the contract, counts only the asking tab's
children, and answers this machine only."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.routes.tab_status as tab_status_routes
import backend.tab_status.child_facts as child_facts
from backend._common.state import SessionDef
from backend._generated import http_endpoints as declared
from backend.tests.tickets.samples import outside_ticket
from backend.tests.tickets.samples import ticket_env  # noqa: F401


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


def test_only_a_program_on_this_machine_may_ask_and_the_tab_must_exist(children):
    far = _client("100.64.0.7").get("/tab-status", params={"tab": "ses_a"})
    assert (far.status_code, far.json()["detail"]["code"]) == (403, "tab_status_local_only")
    unknown = _client().get("/tab-status", params={"tab": "ses_x"})
    assert (unknown.status_code, unknown.json()["detail"]["code"]) == (404, "session_not_found")
