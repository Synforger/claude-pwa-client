"""The machine that keeps a ticket, listing what a tab of the other machine holds (`relay_home.held`, the door
`/agent-messages/tickets/held`): only the tickets outside every boundary that the tab holds and that are not closed, each with
its title and its next step judged for the tab (= those 2 lines and no other), the time a tab last wrote and whether the tab
wrote since a time; no word of the operator's and no writer leaves the machine."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend._common import paths
from backend.routes import tickets as ticket_routes
from backend.tests.async_run import run
from backend.tests.tickets.samples import PEER_ADDRESS, add_line, ask_line, outside_ticket, relay_env  # noqa: F401
from backend.tests.tickets.samples import ticket_env  # noqa: F401
from backend.tickets import relay_home, ticket_entry, ticket_file, ticket_index, ticket_service
from backend.tickets.ticket_entry import Writer

READER = "ses_x"
#: How the index names the reader's tab (= a tab of the machine `company`)
HELD_BY_READER = f"company:{READER}"
LONG_TICKET_LINES = 8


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


def _held(since: str | None = None) -> list[dict]:
    return run(relay_home.held("company", READER, since))["tickets"]


def _relayed_line(ticket: str, text: str) -> None:
    """A line of the other machine's tab, as this machine keeps it (= `<machine>:<tab>` and `<title> @<machine>`)."""
    entry = ticket_entry.make_entry(ticket_entry.ADDED, Writer(HELD_BY_READER, "notes @company", ""), text, at=ticket_service.now())
    ticket_service.write_entry(ticket, paths.TICKETS_DIR, entry)


def test_only_the_open_tickets_outside_every_boundary_the_tab_holds_are_given_newest_first(home):
    first, second, closed, other, inside = (outside_ticket(title=name, holder=HELD_BY_READER)
                                            for name in ("first", "second", "closed", "other", "inside"))
    ticket_index.put(closed, ticket_index.get(closed)._replace(status="closed"))
    ticket_index.put(other, ticket_index.get(other)._replace(holder="company:ses_y"))
    ticket_index.put(inside, ticket_index.get(inside)._replace(place_key="0" * 16))
    assert [item["id"] for item in _held()] == [second, first]


def test_a_line_gives_the_title_the_next_step_and_the_times_and_no_other_line(home):
    ticket = outside_ticket(title="Peer title", holder=HELD_BY_READER)
    ticket_index.put(ticket, ticket_index.get(ticket)._replace(origin="operator", due="2026-12-01"))
    _relayed_line(ticket, "on it\nmore")
    [item] = _held("2000-01-01T00:00:00.000Z")
    assert item == {"id": ticket, "status": "open", "origin": "operator", "opener": "home:ses_a", "due": "2026-12-01",
                    "title": "Peer title", "next": "on it", "last_at": ticket_file.read(home.tickets, ticket)[-1]["at"],
                    "written_since": True}


def test_only_the_title_and_the_next_step_are_judged_for_the_tab_however_long_the_ticket_is(home):
    ticket = outside_ticket(holder=HELD_BY_READER)
    for number in range(LONG_TICKET_LINES):
        add_line(ticket, "ses_b", f"step {number}")
    home.guard.use("read")
    [item] = _held()
    judged = home.guard.calls("read")
    assert len(judged) == 2 and {call["flags"]["--to"] for call in judged} == {HELD_BY_READER}
    assert item["next"] == f"step {LONG_TICKET_LINES - 1}"


def test_a_title_and_a_next_step_the_tab_may_not_read_are_not_given(home):
    ticket = outside_ticket(title="secret title", holder=HELD_BY_READER)
    add_line(ticket, "ses_b", "a secret step")
    home.guard.use("read", read={"refuse_containing": "secret"})
    [item] = _held()
    assert (item["title"], item["next"]) == (None, ticket_entry.HIDDEN_TEXT)


def test_the_operators_words_give_no_line_of_a_tab_and_no_word(home):
    ticket = outside_ticket()
    ask_line(ticket, "ses_a", "A or B?", recommend="A", due="2099-12-31")
    asked_at = ticket_file.read(home.tickets, ticket)[-1]["at"]
    ticket_service.record(ticket, home.tickets, ticket_entry.make_entry(
        ticket_entry.ANSWERED, ticket_entry.CLIENT_WRITER, "Take B", at=ticket_service.now(), asked_at=asked_at))
    ticket_index.put(ticket, ticket_index.get(ticket)._replace(holder=HELD_BY_READER, status="open"))
    [item] = _held()
    assert "Take B" not in str(item) and item["next"] == "A or B?"


def test_written_since_counts_the_tabs_own_lines_only_and_is_none_without_a_time(home):
    ticket = outside_ticket(holder=HELD_BY_READER)
    add_line(ticket, "ses_b", "another tab")
    assert _held("2000-01-01T00:00:00.000Z")[0]["written_since"] is False
    _relayed_line(ticket, "mine")
    assert _held("2000-01-01T00:00:00.000Z")[0]["written_since"] is True
    assert _held()[0]["written_since"] is None


# --- the door ---


def test_the_door_answers_the_other_machine_and_is_not_taken_for_a_tickets_id(door):
    ticket = outside_ticket(holder=HELD_BY_READER)
    answer = door.get("/agent-messages/tickets/held", params={"reader": READER, "since": "2000-01-01T00:00:00.000Z"})
    assert answer.status_code == 200 and [item["id"] for item in answer.json()["tickets"]] == [ticket]


def test_the_door_refuses_any_other_address_a_since_that_is_not_a_time_and_an_empty_reader(door, home):
    app = FastAPI()
    app.include_router(ticket_routes.router)
    stranger = TestClient(app, client=("203.0.113.200", 50000))
    assert stranger.get("/agent-messages/tickets/held", params={"reader": READER}).status_code == 403
    assert door.get("/agent-messages/tickets/held", params={"reader": READER, "since": "yesterday"}).json()["detail"][
        "code"] == "ticket_bad_since"
    assert door.get("/agent-messages/tickets/held", params={"reader": " "}).json()["detail"]["code"] == "ticket_bad_relay"
