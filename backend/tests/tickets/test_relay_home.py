"""The machine that keeps a ticket, receiving the other machine's reads: only a ticket outside every boundary is given, the
other machine's tab is written as `<machine>:<tab>` with no tier, its lines are judged as a reader that has read nothing, the
operator's own words never leave, and the doors that wrote answer `ticket_moved_to_deck`."""
from __future__ import annotations

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend._common import paths
from backend.routes import tickets as ticket_routes
from backend.tests.async_run import run
from backend.tests.tickets.samples import PEER_ADDRESS, add_line, ask_line, outside_ticket, relay_env  # noqa: F401
from backend.tests.tickets.samples import ticket_env  # noqa: F401
from backend.tickets import relay_home, ticket_entry, ticket_file, ticket_index, ticket_service
from backend.tickets.ticket_entry import Writer


@pytest.fixture
def home(relay_env):
    """This machine is `home` and keeps the tickets; `company` is the other."""
    relay_env.configure("home", "company")
    return relay_env


@pytest.fixture
def door(home):
    app = FastAPI()
    app.include_router(ticket_routes.router)
    return TestClient(app, client=(PEER_ADDRESS, 50000))


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _code(coroutine) -> str:
    with pytest.raises(HTTPException) as refused:
        run(coroutine)
    return refused.value.detail["code"]


def _inside_boundary(ticket: str) -> None:
    ticket_index.put(ticket, ticket_index.get(ticket)._replace(place_key="0" * 16))


def _line_of_the_other_machine(ticket: str, text: str) -> None:
    """A line of the other machine's tab `ses_x`, as this machine keeps it (= `<machine>:<tab>` and `<title> @<machine>`)."""
    entry = ticket_entry.make_entry(ticket_entry.ADDED, Writer("company:ses_x", "notes @company", ""), text, at=ticket_service.now())
    ticket_service.write_entry(ticket, paths.TICKETS_DIR, entry)


def test_a_ticket_inside_a_boundary_is_not_given_to_the_other_machine(home):
    ticket = outside_ticket()
    _inside_boundary(ticket)
    assert _code(relay_home.show("company", ticket, "ses_x")) == "ticket_inside_boundary"


def test_the_list_for_the_other_machine_gives_the_origin_and_the_due_day(home):
    ticket = outside_ticket()
    ticket_index.put(ticket, ticket_index.get(ticket)._replace(origin="operator", due="2026-12-01"))
    [item] = run(relay_home.list_tickets("company"))["tickets"]
    assert (item["origin"], item["due"]) == ("operator", "2026-12-01")


# --- show and list ---


def test_show_gives_no_word_of_the_operator_to_the_other_machine_only_the_kind_and_the_time(home):
    ticket = outside_ticket()
    ask_line(ticket, "ses_a", "A or B?", recommend="A", due="2099-12-31")
    asked_at = ticket_file.read(home.tickets, ticket)[-1]["at"]
    ticket_service.record(ticket, home.tickets, ticket_entry.make_entry(
        ticket_entry.ANSWERED, ticket_entry.CLIENT_WRITER, "Take B", at=ticket_service.now(), asked_at=asked_at))
    answer = run(relay_home.show("company", ticket, "ses_x"))
    kinds = [(entry["kind"], entry.get("hidden", False)) for entry in answer["entries"]]
    assert kinds == [("opened", False), ("asked", False), ("answered", True)]
    answered = answer["entries"][-1]
    assert set(answered) == {"kind", "at", "hidden", "text"} and "Take B" not in str(answer)


def test_show_gives_no_word_of_an_overturn_either(home):
    ticket = outside_ticket()
    ticket_service.record(ticket, home.tickets, ticket_entry.make_entry(
        ticket_entry.OVERTURNED, ticket_entry.CLIENT_WRITER, "a private word", at=ticket_service.now(), decided_at="t"))
    answer = run(relay_home.show("company", ticket, "ses_x"))
    overturned = answer["entries"][-1]
    assert (overturned["kind"], overturned["hidden"]) == ("overturned", True) and "private word" not in str(answer)


def test_show_judges_each_line_for_the_reader_as_a_tab_of_the_other_machine(home):
    ticket = outside_ticket()
    add_line(ticket, "ses_b", "a secret line")
    home.guard.use("read", read={"refuse_containing": "secret"})
    answer = run(relay_home.show("company", ticket, "ses_x"))
    assert [entry.get("hidden", False) for entry in answer["entries"]] == [False, True]
    assert {call["flags"]["--to"] for call in home.guard.calls("read")} == {"company:ses_x"}


def test_show_names_no_writer_the_other_machines_tab_may_not_know(home):
    ticket = outside_ticket()
    home.guard.use("read", read={"refuse_containing": "client work"})
    first = run(relay_home.show("company", ticket, "ses_x"))["entries"][0]
    assert (first["tab"], first["tab_title"], first["tier"]) == ("home:ses_a", "別の境界のタブ", "")


def test_show_writes_the_tabs_as_the_other_machine_reads_them(home):
    ticket = outside_ticket(holder="ses_b")
    _line_of_the_other_machine(ticket, "x")
    ticket_index.put(ticket, ticket_index.get(ticket)._replace(holder="company:ses_x"))
    answer = run(relay_home.show("company", ticket, "ses_x"))
    assert (answer["holder"], answer["opener"], answer["home"], answer["place_outside"]) == ("ses_x", "home:ses_a", "home", True)
    assert [entry["tab"] for entry in answer["entries"]] == ["home:ses_a", "ses_x"]


def test_the_list_has_only_the_tickets_outside_every_boundary_and_no_title(home):
    outside, inside = outside_ticket(title="Plain"), outside_ticket(title="Inside title")
    _inside_boundary(inside)
    answer = run(relay_home.list_tickets("company"))
    assert [item["id"] for item in answer["tickets"]] == [outside]
    assert set(answer["tickets"][0]) == {"id", "opened_at", "status", "wants", "holder", "opener", "origin", "due",
                                         "last_tab_at"}
    assert answer["tickets"][0]["last_tab_at"] == answer["tickets"][0]["opened_at"]
    assert "Plain" not in str(answer) and inside not in str(answer) and "Inside title" not in str(answer)
    assert answer["tickets"][0]["holder"] == "home:ses_a"


def test_the_list_logs_how_many_tickets_it_read_and_how_long_it_took(home, caplog):
    outside_ticket(title="Plain")
    with caplog.at_level("INFO", logger="backend.tickets.relay_home"):
        run(relay_home.list_tickets("company"))
    lines = [record.getMessage() for record in caplog.records if record.getMessage().startswith("ticket relayed in: op=list")]
    assert len(lines) == 1 and lines[0].startswith("ticket relayed in: op=list id=- from=company rows=1 outside=1 total_s=")


# --- the doors ---


def test_the_doors_answer_the_configured_other_machine_only(home):
    app = FastAPI()
    app.include_router(ticket_routes.router)
    ticket = outside_ticket()
    for caller in (TestClient(app, client=("203.0.113.77", 1)), TestClient(app)):
        answers = [caller.post(f"/agent-messages/tickets/{ticket}/entries"),
                   caller.post(f"/agent-messages/tickets/{ticket}/close"),
                   caller.post(f"/agent-messages/tickets/{ticket}/pass"),
                   caller.post(f"/agent-messages/tickets/{ticket}/notify"),
                   caller.get(f"/agent-messages/tickets/{ticket}", params={"reader": "s"}), caller.get("/agent-messages/tickets")]
        assert [_error(answer) for answer in answers] == [(403, "agent_message_unknown_peer")] * 6
    assert [entry["kind"] for entry in ticket_file.read(home.tickets, ticket)] == ["opened"]


def test_the_doors_that_read_take_the_other_machines_calls(home, door):
    ticket = outside_ticket()
    _line_of_the_other_machine(ticket, "hi")
    assert door.get(f"/agent-messages/tickets/{ticket}", params={"reader": "ses_x"}).json()["entries"][-1]["text"] == "hi"
    assert [item["id"] for item in door.get("/agent-messages/tickets").json()["tickets"]] == [ticket]


@pytest.mark.parametrize("ending, word", [("entries", "add"), ("close", "close"), ("pass", "pass"), ("notify", "notify")])
def test_the_doors_that_wrote_answer_that_tickets_moved_to_deck_and_write_nothing(home, door, ending, word):
    ticket = outside_ticket()
    answer = door.post(f"/agent-messages/tickets/{ticket}/{ending}", json={"from_session": "ses_x", "from_title": "notes", "text": "x"})
    assert _error(answer) == (410, "ticket_moved_to_deck")
    assert answer.json()["detail"]["params"]["door"] == word
    assert [entry["kind"] for entry in ticket_file.read(home.tickets, ticket)] == ["opened"]
    assert ticket_index.get(ticket).status == "open"


def test_a_ticket_that_is_not_here_is_404_through_the_doors(home, door):
    assert _error(door.get("/agent-messages/tickets/home-261119-77", params={"reader": "s"})) == (404, "ticket_unknown")
    assert _error(door.get("/agent-messages/tickets/not-an-id", params={"reader": "s"})) == (404, "ticket_unknown")
