"""Reading a ticket the other machine keeps: the home answers it and the answer comes back as it was; a machine that does not
answer is `ticket_peer_down`; the doors that wrote answer `ticket_moved_to_deck` at once, whoever keeps the ticket."""
from __future__ import annotations

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.routes import tickets as ticket_routes
from backend.tests.tickets.samples import PEER_URL, make_ticket, relay_env  # noqa: F401
from backend.tests.tickets.samples import ticket_env  # noqa: F401
from backend.tickets import ticket_relay

REMOTE = "home-261119-07"       # kept on `home`; this machine is `company`


@pytest.fixture
def company(relay_env):
    """This machine is `company`, and `home` keeps the tickets."""
    relay_env.configure("company", "home")
    return relay_env


@pytest.fixture
def client(company):
    app = FastAPI()
    app.include_router(ticket_routes.router)
    return TestClient(app)


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _error_of(call) -> str:
    with pytest.raises(HTTPException) as refused:
        call()
    return refused.value.detail["code"]


def test_the_home_of_a_ticket_is_the_machine_at_the_head_of_its_id(company):
    assert ticket_relay.home_of("company-261119-01") is None
    home = ticket_relay.home_of(REMOTE)
    assert home.name == "home" and home.peer["url"] == PEER_URL


def test_a_ticket_of_a_machine_that_is_not_configured_is_unknown(company):
    assert _error_of(lambda: ticket_relay.home_of("office-261119-01")) == "ticket_unknown"


def test_show_asks_the_home_with_the_tab_as_the_reader_and_prints_what_it_answers(company, client):
    body = {"ok": True, "id": REMOTE, "status": "open", "holder": "home:ses_h", "entries": [], "home": "home"}
    company.peer_says[REMOTE] = (200, body)
    answer = client.get(f"/tickets/{REMOTE}", params={"reader": "ses_a"})
    assert answer.json() == body
    assert company.carried == [(f"{PEER_URL}/agent-messages/tickets/{REMOTE}?reader=ses_a", None)]


@pytest.mark.parametrize("method, path, data", [
    ("post", f"/tickets/{REMOTE}/entries", {"from": "ses_a", "text": "I did it"}),
    ("post", f"/tickets/{REMOTE}/close", {"from": "ses_a", "text": "done"}),
    ("post", f"/tickets/{REMOTE}/pass", {"from": "ses_a", "to": "notes"}),
    ("post", f"/tickets/{REMOTE}/withdraw", {"from": "ses_a", "text": "answered in the chat"}),
    ("post", f"/tickets/{REMOTE}/asks", {"from": "ses_a", "kind": "decide", "text": "A or B?", "due": "2099-12-31"}),
])
def test_the_doors_that_wrote_are_refused_for_deck_before_they_look_at_whose_ticket_it_is_and_nothing_is_carried(
        company, client, method, path, data):
    assert _error(client.post(path, data=data)) == (410, "ticket_moved_to_deck")
    assert company.carried == []


def test_the_operators_doors_are_refused_for_deck_for_a_ticket_of_the_other_machine_and_nothing_is_carried(company, client):
    for answer in (client.get(f"/tickets/{REMOTE}/answer"), client.post(f"/tickets/{REMOTE}/answer", json={"asked_at": "t", "text": "x"}),
                   client.post(f"/tickets/{REMOTE}/answer/holder", json={"to": "ses_b"}),
                   client.post(f"/tickets/{REMOTE}/answer/seen"), client.post(f"/tickets/{REMOTE}/overturn", json={"decided_at": "t"})):
        assert _error(answer) == (410, "ticket_moved_to_deck")
    assert company.carried == []


def test_a_machine_that_does_not_answer_is_503_and_nothing_is_kept(company, client):
    company.peer_says[REMOTE] = company.down
    answer = client.get(f"/tickets/{REMOTE}", params={"reader": "ses_a"})
    assert _error(answer) == (503, "ticket_peer_down")
    assert "戻ってからやり直してください" in answer.json()["detail"]["message"]


def test_the_homes_refusal_comes_back_with_its_status_and_code(company, client):
    company.peer_says[REMOTE] = (403, {"detail": {"code": "ticket_inside_boundary", "message": "inside"}})
    assert _error(client.get(f"/tickets/{REMOTE}", params={"reader": "ses_a"})) == (403, "ticket_inside_boundary")


def test_a_refusal_with_no_code_is_the_peer_failed(company, client):
    company.peer_says[REMOTE] = (500, {})
    assert _error(client.get(f"/tickets/{REMOTE}", params={"reader": "ses_a"})) == (500, "ticket_peer_failed")


def test_a_tab_whose_account_may_not_talk_to_that_machine_reads_nothing_there(company, client):
    company.configure("company", "home", accounts=["work"])
    answer = client.get(f"/tickets/{REMOTE}", params={"reader": "ses_a"})
    assert _error(answer) == (403, "agent_message_peer_not_allowed") and company.carried == []


def test_a_ticket_of_this_machine_is_not_carried(company, client):
    ticket = make_ticket()
    assert ticket.startswith("company-")
    assert client.get(f"/tickets/{ticket}", params={"reader": "ses_a"}).status_code == 200
    assert company.carried == []


def test_a_ticket_of_a_machine_that_is_not_configured_is_404_to_read(company, client):
    answer = client.get("/tickets/office-261119-01", params={"reader": "ses_a"})
    assert _error(answer) == (404, "ticket_unknown") and company.carried == []
