"""The doors of the tickets: the ones that read (the forms, the values they refuse, the answers), the ones that wrote and are
refused for Deck whatever the form says, and that they answer this machine only."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend.routes.tickets as ticket_routes
from backend.tests.tickets.samples import PEER_ADDRESS, add_line, ask_line, close_line, make_ticket, relay_env, ticket_env  # noqa: F401
from backend._common import paths
from backend.tickets import relocate_memory, ticket_index


@pytest.fixture
def client(ticket_env):
    app = FastAPI()
    app.include_router(ticket_routes.router)
    return TestClient(app)


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


#: Every door that wrote: its path, a form or a body it used to take, and the Deck command its sentence names
WRITING_DOORS = [
    ("/tickets", {"from": "ses_a", "title": "Title", "text": "Request"}, "tabs deck add"),
    ("/tickets", {"from": "nobody"}, "tabs deck add"),
    ("/tickets/home-261119-01/entries", {"from": "ses_a", "text": "x", "waiting": "true", "due": "2026-12-01"}, "tabs deck set"),
    ("/tickets/home-261119-01/entries", {"from": "nobody", "text": " ", "due": "2026-13-01"}, "tabs deck set"),
    ("/tickets/home-261119-01/pass", {"from": "ses_a", "to": "ses_b"}, "tabs deck add"),
    ("/tickets/home-261119-01/pass", {"from": "ses_a"}, "tabs send"),
    ("/tickets/home-261119-01/asks", {"from": "ses_a", "kind": "decide", "text": "A or B?", "due": "2099-12-31"}, "tabs deck ask"),
    ("/tickets/home-261119-01/asks", {"from": "ses_a", "kind": "later"}, "tabs deck ask"),
    ("/tickets/home-261119-01/withdraw", {"from": "ses_a", "text": "answered in the chat"}, "tabs deck answer"),
    ("/tickets/home-261119-01/withdraw", {"from": "ses_a", "text": " "}, "tabs deck answer"),
    ("/tickets/home-261119-01/close", {"from": "ses_a", "text": "done"}, "tabs deck done"),
    ("/tickets/home-261119-01/close", {"from": "ses_a"}, "tabs deck done"),
]


@pytest.mark.parametrize(("path", "form", "message"), WRITING_DOORS)
def test_every_door_that_wrote_is_refused_for_deck_whatever_the_form_says(client, path, form, message):
    answer = client.post(path, data=form)
    assert _error(answer) == (410, "ticket_moved_to_deck")
    assert message in answer.json()["detail"]["message"]
    assert ticket_index.rows() == {}


@pytest.mark.parametrize(("path", "body", "message"), [
    ("/tickets/home-261119-01/answer", {"asked_at": "t", "text": "B"}, "tabs deck answer"),
    ("/tickets/home-261119-01/answer", {}, "tabs deck answer"),
    ("/tickets/home-261119-01/overturn", {"decided_at": "t", "text": "no"}, "Deck"),
    ("/tickets/home-261119-01/answer/holder", {"to": "ses_b"}, "tabs deck answer"),
    ("/tickets/home-261119-01/answer/seen", {}, "tabs deck answer"),
])
def test_the_doors_of_the_operators_screen_are_refused_for_deck_too(client, path, body, message):
    answer = client.post(path, json=body)
    assert _error(answer) == (410, "ticket_moved_to_deck")
    assert message in answer.json()["detail"]["message"]
    assert _error(client.get("/tickets/home-261119-01/answer")) == (410, "ticket_moved_to_deck")


def test_a_ticket_is_not_changed_by_a_refused_door(client):
    ticket = make_ticket()
    for path, form in ((f"/tickets/{ticket}/pass", {"from": "ses_a", "to": "ses_b"}),
                       (f"/tickets/{ticket}/asks", {"from": "ses_a", "kind": "mac", "text": "x"}),
                       (f"/tickets/{ticket}/entries", {"from": "ses_a", "text": "x"}),
                       (f"/tickets/{ticket}/close", {"from": "ses_a"})):
        assert _error(client.post(path, data=form)) == (410, "ticket_moved_to_deck")
    row = ticket_index.get(ticket)
    assert (row.holder, row.status) == ("ses_a", "open")


def test_the_doors_the_other_machines_tab_wrote_through_are_refused_as_well(relay_env):
    relay_env.configure("home", "company")
    app = FastAPI()
    app.include_router(ticket_routes.router)
    peer = TestClient(app, client=(PEER_ADDRESS, 50000))
    for ending, door in (("pass", "pass"), ("entries", "add"), ("close", "close"), ("notify", "notify")):
        answer = peer.post(f"/agent-messages/tickets/home-261119-01/{ending}", json={"from_session": "ses_x", "from_title": "notes"})
        assert _error(answer) == (410, "ticket_moved_to_deck") and answer.json()["detail"]["params"]["door"] == door
    assert ticket_index.rows() == {}


def test_the_listing_gives_the_titles(client):
    make_ticket(title="Listed")
    assert [row["title"] for row in client.get("/tickets").json()["tickets"]] == ["Listed"]


def test_a_text_that_is_not_an_id_is_an_unknown_ticket_not_a_file_name(client):
    assert _error(client.get("/tickets/home-261119-01.jsonl", params={"reader": "ses_a"})) == (404, "ticket_unknown")
    assert _error(client.get("/tickets/not-an-id", params={"reader": "ses_a"})) == (404, "ticket_unknown")


def test_reading_needs_a_reader_that_is_a_tab(client):
    ticket = make_ticket()
    assert _error(client.get(f"/tickets/{ticket}", params={"reader": "nobody"})) == (400, "ticket_unknown_sender")
    assert client.get(f"/tickets/{ticket}").status_code == 422


def test_a_ticket_is_read_back_with_every_line_it_was_given(client):
    ticket = make_ticket()
    add_line(ticket, "ses_b", "step")
    ask_line(ticket, "ses_a", "A or B?", recommend="A", due="2099-12-31")
    close_line(ticket, "ses_a", "done")
    shown = client.get(f"/tickets/{ticket}", params={"reader": "ses_c"}).json()
    assert [entry["kind"] for entry in shown["entries"]] == ["opened", "added", "asked", "closed", "tally"]
    assert shown["entries"][2]["recommend"] == "A" and shown["status"] == "closed"


def test_no_door_answers_a_call_from_another_machine(ticket_env):
    app = FastAPI()
    app.include_router(ticket_routes.router)
    remote = TestClient(app, client=("203.0.113.9", 50000))
    calls = [remote.post("/tickets", data={"from": "ses_a", "title": "t", "text": "x"}),
             remote.post("/tickets/home-261119-01/entries", data={"from": "ses_a", "text": "x"}),
             remote.post("/tickets/home-261119-01/asks", data={"from": "ses_a", "kind": "mac", "text": "x", "due": "2099-12-31"}),
             remote.post("/tickets/home-261119-01/withdraw", data={"from": "ses_a", "text": "x"}),
             remote.post("/tickets/home-261119-01/answer", json={"asked_at": "x", "text": "x"}),
             remote.post("/tickets/home-261119-01/close", data={"from": "ses_a"}),
             remote.post("/tickets/home-261119-01/pass", data={"from": "ses_a", "to": "ses_b"}),
             remote.get("/tickets/home-261119-01", params={"reader": "ses_a"}), remote.get("/tickets"),
             remote.get("/tickets/held", params={"tab": "ses_a"}), remote.get("/tickets/relocate-stays")]
    assert [_error(call) for call in calls] == [(403, "ticket_local_only")] * 11
    assert ticket_index.rows() == {}


def test_the_operators_phone_through_tailscale_serve_reaches_the_screens_doors_only_to_be_refused_for_deck(client):
    # uvicorn shows the phone's tailnet address (the X-Forwarded-For serve writes) in place of this machine's own
    phone = TestClient(client.app, client=("100.126.219.24", 0), headers={"X-Forwarded-Host": "machine.tailnet.example"})
    assert _error(phone.get("/tickets/home-261119-01/answer")) == (410, "ticket_moved_to_deck")
    assert _error(phone.post("/tickets", data={"from": "ses_a", "title": "t", "text": "x"})) == (403, "ticket_local_only")
    funnel = TestClient(client.app, client=("203.0.113.9", 0), headers={"X-Forwarded-Host": "machine.tailnet.example"})
    assert _error(funnel.get("/tickets/home-261119-01/answer")) == (403, "ticket_local_only")


def test_the_listing_gives_the_origin_the_due_day_and_the_marks_of_each_ticket(client):
    make_ticket(title="Late", due="2000-01-01")
    make_ticket(title="Plain")
    listed = {row["title"]: row for row in client.get("/tickets").json()["tickets"]}
    assert [(listed[title]["origin"], listed[title]["due"], listed[title]["marks"]) for title in ("Late", "Plain")] == [
        ("self", "2000-01-01", ["overdue"]), ("self", None, [])]


def test_the_listing_gives_a_ticket_that_waits_with_its_state_and_no_mark_for_a_closed_one(client):
    waiting, closed = make_ticket(title="Waits", due="2000-01-01"), make_ticket(title="Closed", due="2000-01-01")
    add_line(waiting, "ses_a", "waits", waiting=True)
    close_line(closed, "ses_a")
    listed = {row["title"]: row for row in client.get("/tickets").json()["tickets"]}
    assert (listed["Waits"]["status"], listed["Waits"]["marks"]) == ("waiting", ["overdue"])
    assert (listed["Closed"]["status"], listed["Closed"]["marks"]) == ("closed", [])


def test_the_tickets_a_tab_holds_are_read_at_held_and_not_taken_for_a_ticket_called_held(client):
    ticket = make_ticket()
    answer = client.get("/tickets/held", params={"tab": "ses_a", "since": "2000-01-01T00:00:00Z"})
    assert answer.status_code == 200
    body = answer.json()
    assert (body["ok"], body["tab"], body["peer_unreachable"]) == (True, "ses_a", [])
    assert [(item["id"], item["status"], item["written_since"]) for item in body["tickets"]] == [(ticket, "open", True)]


def test_held_without_since_leaves_written_since_null(client):
    make_ticket()
    assert client.get("/tickets/held", params={"tab": "ses_a"}).json()["tickets"][0]["written_since"] is None


def test_held_refuses_a_tab_that_is_not_one_and_a_time_that_is_not_one(client):
    assert _error(client.get("/tickets/held", params={"tab": "nobody"})) == (400, "ticket_unknown_sender")
    assert _error(client.get("/tickets/held", params={"tab": "ses_a", "since": "yesterday"})) == (400, "ticket_bad_since")
    assert client.get("/tickets/held").status_code == 422


def _row_of_status(status: str | None) -> ticket_index.IndexRow | None:
    """An index row of a ticket with `status`, None for a ticket the index has no row of."""
    return None if status is None else ticket_index.IndexRow("outside", "ses_a", "ses_a", status, None)


def test_the_tickets_the_start_left_for_a_person_are_read_by_code_with_their_status_in_the_index(client, monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    assert client.get("/tickets/relocate-stays").json() == {"ok": True, "stays": {}, "judged_at": None}
    key = relocate_memory.Key("sha", "rule", True, "/tier")
    relocate_memory.save({"b-02": relocate_memory.row_of(relocate_memory.OUTSIDE_BOUNDARY, key, 100.0),
                          "a-01": relocate_memory.row_of(relocate_memory.OUTSIDE_BOUNDARY, key, 300.0),
                          "c-03": relocate_memory.row_of(relocate_memory.OPENER_REMOVED, key, 200.0)})
    monkeypatch.setattr(ticket_index, "get", lambda ticket: _row_of_status({"a-01": "closed", "c-03": "open"}.get(ticket)))
    assert client.get("/tickets/relocate-stays").json() == {
        "ok": True, "judged_at": 300.0,
        "stays": {"outside_boundary": [{"id": "a-01", "status": "closed"}, {"id": "b-02", "status": None}],
                  "opener_removed": [{"id": "c-03", "status": "open"}]}}


def test_the_door_of_the_stays_is_not_taken_for_a_ticket_id_and_reads_nothing_when_the_file_is_broken(client, monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    (tmp_path / "data").mkdir()
    relocate_memory.memory_path().write_text("not json {")
    assert client.get("/tickets/relocate-stays").json() == {"ok": True, "stays": {}, "judged_at": None}
