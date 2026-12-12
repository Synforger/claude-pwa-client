"""The doors of the tickets: the forms, the values they refuse, the answers, that `new`, `pass` and `ask` are refused for Deck, and
that they answer this machine only."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend.routes.tickets as ticket_routes
from backend.tests.async_run import run
from backend.tests.tickets.samples import PEER_ADDRESS, relay_env, ticket_env  # noqa: F401
from backend.tickets import ticket_index, ticket_service


@pytest.fixture
def client(ticket_env):
    app = FastAPI()
    app.include_router(ticket_routes.router)
    return TestClient(app)


def _open(title: str = "Title", due: str | None = None) -> str:
    """A ticket as the service writes it: the door that opened one is refused now."""
    return run(ticket_service.open_ticket("ses_a", title, "Request", operator_said=False, due=due))["id"]


def _ask(ticket: str, kind: str = "decide", text: str = "A or B?", recommend: str | None = None) -> None:
    run(ticket_service.ask("ses_a", ticket, kind, text, recommend, due="2099-12-31"))


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


@pytest.mark.parametrize(("path", "form", "message"), [
    ("/tickets", {"from": "ses_a", "title": "Title", "text": "Request"}, "tabs deck add"),
    ("/tickets", {"from": "nobody"}, "tabs deck add"),
    ("/tickets/home-261119-01/pass", {"from": "ses_a", "to": "ses_b"}, "tabs deck add"),
    ("/tickets/home-261119-01/pass", {"from": "ses_a"}, "tabs send"),
    ("/tickets/home-261119-01/asks", {"from": "ses_a", "kind": "decide", "text": "A or B?", "due": "2099-12-31"}, "tabs deck ask"),
    ("/tickets/home-261119-01/asks", {"from": "ses_a", "kind": "later"}, "tabs deck ask"),
])
def test_new_pass_and_ask_are_refused_for_deck_whatever_the_form_says(client, path, form, message):
    answer = client.post(path, data=form)
    assert _error(answer) == (410, "ticket_moved_to_deck")
    assert message in answer.json()["detail"]["message"]
    assert ticket_index.rows() == {}


def test_a_held_ticket_is_not_changed_by_a_refused_pass_or_ask(client):
    ticket = _open()
    assert _error(client.post(f"/tickets/{ticket}/pass", data={"from": "ses_a", "to": "ses_b"})) == (410, "ticket_moved_to_deck")
    assert _error(client.post(f"/tickets/{ticket}/asks", data={"from": "ses_a", "kind": "mac", "text": "x"})) == (410, "ticket_moved_to_deck")
    assert (ticket_index.get(ticket).holder, ticket_index.get(ticket).status) == ("ses_a", "open")


def test_the_door_the_other_machines_tab_hands_a_ticket_through_is_refused_as_well(relay_env):
    relay_env.configure("home", "company")
    app = FastAPI()
    app.include_router(ticket_routes.router)
    peer = TestClient(app, client=(PEER_ADDRESS, 50000))
    answer = peer.post("/agent-messages/tickets/home-261119-01/pass",
                       json={"from_session": "ses_x", "from_title": "notes", "to_machine": "home", "to": "slides"})
    assert _error(answer) == (410, "ticket_moved_to_deck")
    assert ticket_index.rows() == {}
    assert relay_env.typed == []


def test_an_entry_and_a_close_change_the_state_and_are_read_back(client):
    ticket = _open()
    assert client.post(f"/tickets/{ticket}/entries", data={"from": "ses_b", "text": "step"}).json()["status"] == "open"
    _ask(ticket, recommend="A")
    assert client.post(f"/tickets/{ticket}/close", data={"from": "ses_a", "text": "done"}).json()["status"] == "closed"
    shown = client.get(f"/tickets/{ticket}", params={"reader": "ses_c"}).json()
    assert [entry["kind"] for entry in shown["entries"]] == ["opened", "added", "asked", "closed", "tally"]
    assert shown["entries"][2]["recommend"] == "A"


def test_a_close_needs_no_text(client):
    ticket = _open()
    assert client.post(f"/tickets/{ticket}/close", data={"from": "ses_a"}).json()["status"] == "closed"


def test_the_listing_gives_the_titles(client):
    _open(title="Listed")
    assert [row["title"] for row in client.get("/tickets").json()["tickets"]] == ["Listed"]


@pytest.mark.parametrize(("path", "form", "expected"), [
    ("/tickets/home-261119-01/entries", {"from": "ses_a", "text": " "}, (400, "ticket_empty")),
    ("/tickets/home-261119-01/entries", {"from": "nobody", "text": "x"}, (400, "ticket_unknown_sender")),
    ("/tickets/home-261119-01/entries", {"from": "ses_a", "text": "x"}, (404, "ticket_unknown")),
    ("/tickets/home-261119-01/close", {"from": "ses_a"}, (404, "ticket_unknown")),
    ("/tickets/home-261119-01/withdraw", {"from": "ses_a", "text": " "}, (400, "ticket_empty")),
    ("/tickets/home-261119-01/withdraw", {"from": "ses_a", "text": "x"}, (404, "ticket_unknown")),
    ("/tickets/home-261119-01/entries", {"from": "ses_a", "text": "x", "due": "2026-13-01"}, (400, "ticket_bad_due")),
])
def test_a_bad_form_is_refused_with_its_code_before_anything_is_written(client, ticket_env, path, form, expected):
    assert _error(client.post(path, data=form)) == expected
    assert ticket_index.rows() == {}


def test_a_text_that_is_not_an_id_is_an_unknown_ticket_not_a_file_name(client):
    assert _error(client.get("/tickets/home-261119-01.jsonl", params={"reader": "ses_a"})) == (404, "ticket_unknown")
    assert _error(client.get("/tickets/not-an-id", params={"reader": "ses_a"})) == (404, "ticket_unknown")


def test_reading_needs_a_reader_that_is_a_tab(client):
    ticket = _open()
    assert _error(client.get(f"/tickets/{ticket}", params={"reader": "nobody"})) == (400, "ticket_unknown_sender")
    assert client.get(f"/tickets/{ticket}").status_code == 422


def test_a_closed_ticket_answers_409_with_its_code(client):
    ticket = _open()
    client.post(f"/tickets/{ticket}/close", data={"from": "ses_a"})
    assert _error(client.post(f"/tickets/{ticket}/entries", data={"from": "ses_a", "text": "x"})) == (409, "ticket_closed")


def test_a_question_taken_back_opens_the_ticket(client):
    ticket = _open()
    _ask(ticket)
    assert client.post(f"/tickets/{ticket}/withdraw", data={"from": "ses_a", "text": "answered A in the chat"}).json() == {
        "ok": True, "id": ticket, "status": "open"}
    assert _error(client.post(f"/tickets/{ticket}/withdraw", data={"from": "ses_a", "text": "again"})) == (409, "ticket_not_waiting")


def test_no_door_answers_a_call_from_another_machine(ticket_env):
    app = FastAPI()
    app.include_router(ticket_routes.router)
    remote = TestClient(app, client=("203.0.113.9", 50000))
    calls = [remote.post("/tickets", data={"from": "ses_a", "title": "t", "text": "x"}),
             remote.post("/tickets/home-261119-01/entries", data={"from": "ses_a", "text": "x"}),
             remote.post("/tickets/home-261119-01/asks", data={"from": "ses_a", "kind": "mac", "text": "x", "due": "2099-12-31"}),
             remote.post("/tickets/home-261119-01/answer", json={"asked_at": "x", "text": "x"}),
             remote.post("/tickets/home-261119-01/close", data={"from": "ses_a"}),
             remote.post("/tickets/home-261119-01/pass", data={"from": "ses_a", "to": "ses_b"}),
             remote.get("/tickets/home-261119-01", params={"reader": "ses_a"}), remote.get("/tickets"),
             remote.get("/tickets/held", params={"tab": "ses_a"})]
    assert [_error(call) for call in calls] == [(403, "ticket_local_only")] * 9
    assert ticket_index.rows() == {}



def test_the_operators_phone_reads_a_ticket_through_tailscale_serve_and_the_tabs_doors_stay_shut(client):
    # uvicorn shows the phone's tailnet address (the X-Forwarded-For serve writes) in place of this machine's own
    ticket = _open()
    phone = TestClient(client.app, client=("100.126.219.24", 0), headers={"X-Forwarded-Host": "machine.tailnet.example"})
    read = phone.get(f"/tickets/{ticket}/answer")
    assert read.status_code == 200 and read.json()["id"] == ticket
    assert _error(phone.post("/tickets", data={"from": "ses_a", "title": "t", "text": "x"})) == (403, "ticket_local_only")
    funnel = TestClient(client.app, client=("203.0.113.9", 0), headers={"X-Forwarded-Host": "machine.tailnet.example"})
    assert _error(funnel.get(f"/tickets/{ticket}/answer")) == (403, "ticket_local_only")


def test_a_ticket_is_opened_with_a_due_day_and_an_entry_can_set_the_ticket_aside_with_one(client):
    ticket = _open(due="2026-12-01")
    assert ticket_index.get(ticket).due == "2026-12-01"
    waiting = client.post(f"/tickets/{ticket}/entries", data={"from": "ses_a", "text": "waits for the review", "waiting": "true",
                                                              "due": "2026-12-05"})
    assert waiting.json() == {"ok": True, "id": ticket, "status": "waiting"}
    assert (ticket_index.get(ticket).status, ticket_index.get(ticket).due) == ("waiting", "2026-12-05")
    assert client.post(f"/tickets/{ticket}/entries", data={"from": "ses_a", "text": "went on"}).json()["status"] == "open"


def test_the_listing_gives_the_origin_the_due_day_and_the_marks_of_each_ticket(client):
    _open(title="Late", due="2000-01-01")
    _open(title="Plain")
    listed = {row["title"]: row for row in client.get("/tickets").json()["tickets"]}
    assert [(listed[title]["origin"], listed[title]["due"], listed[title]["marks"]) for title in ("Late", "Plain")] == [
        ("self", "2000-01-01", ["overdue"]), ("self", None, [])]


def test_the_listing_gives_a_ticket_that_waits_with_its_state_and_no_mark_for_a_closed_one(client):
    waiting, closed = _open(title="Waits", due="2000-01-01"), _open(title="Closed", due="2000-01-01")
    client.post(f"/tickets/{waiting}/entries", data={"from": "ses_a", "text": "waits", "waiting": "true"})
    client.post(f"/tickets/{closed}/close", data={"from": "ses_a"})
    listed = {row["title"]: row for row in client.get("/tickets").json()["tickets"]}
    assert (listed["Waits"]["status"], listed["Waits"]["marks"]) == ("waiting", ["overdue"])
    assert (listed["Closed"]["status"], listed["Closed"]["marks"]) == ("closed", [])


def test_the_tickets_a_tab_holds_are_read_at_held_and_not_taken_for_a_ticket_called_held(client):
    ticket = _open()
    answer = client.get("/tickets/held", params={"tab": "ses_a", "since": "2000-01-01T00:00:00Z"})
    assert answer.status_code == 200
    body = answer.json()
    assert (body["ok"], body["tab"], body["peer_unreachable"]) == (True, "ses_a", [])
    assert [(item["id"], item["status"], item["written_since"]) for item in body["tickets"]] == [(ticket, "open", True)]


def test_held_without_since_leaves_written_since_null(client):
    _open()
    assert client.get("/tickets/held", params={"tab": "ses_a"}).json()["tickets"][0]["written_since"] is None


def test_held_refuses_a_tab_that_is_not_one_and_a_time_that_is_not_one(client):
    assert _error(client.get("/tickets/held", params={"tab": "nobody"})) == (400, "ticket_unknown_sender")
    assert _error(client.get("/tickets/held", params={"tab": "ses_a", "since": "yesterday"})) == (400, "ticket_bad_since")
    assert client.get("/tickets/held").status_code == 422
