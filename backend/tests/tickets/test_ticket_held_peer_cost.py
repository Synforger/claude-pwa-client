"""What `tabs ticket mine` costs the other machine that keeps some of the tab's tickets: one call, and the guard's commands for
the 2 lines the list shows of each ticket (its title and its next step), however many lines the tickets have. The other machine
is played by this process's own receiving end (`relay_home`), reached through the replaced network call, so the commands it
runs are counted with the real doors in between."""
from __future__ import annotations

import asyncio
import urllib.parse

import pytest

from backend.peers import peer_call
from backend.tests.async_run import run
from backend.tests.tickets.samples import PEER_URL, outside_ticket, relay_env  # noqa: F401
from backend.tests.tickets.samples import ticket_env  # noqa: F401
from backend.tickets import guard_command, relay_home, relay_judgement, ticket_entry, ticket_file, ticket_held, ticket_service

TICKET_COUNT = 2
LINES_PER_TICKET = 10
#: The lines of a ticket the list shows, and so the most the other machine may judge for it
JUDGED_PER_TICKET = 2
#: The name the other machine knows this one by (= the process plays both, so its tickets name the holder `home:ses_a`)
CALLER = "home"
HOLDER = "ses_a"


@pytest.fixture
def company(relay_env, monkeypatch):
    """The other machine answers through `relay_home`: its list, a ticket's `show` and the list of what a tab holds (a door
    that is not there answers as a machine without it does: 404 `ticket_unknown`). Every call is in `calls`, and every
    command the guard runs for the reader there (= the session `home:ses_a`) in `judged`."""
    relay_env.guard.use("read", "covers")
    state = {"calls": [], "judged": []}

    async def run_command(command, names, text=None):
        if names.get("session", "").startswith(f"{CALLER}:"):
            state["judged"].append(text)
        return guard_command.CommandResult(0, "", "")

    def answer(url: str) -> tuple[int, dict]:
        parts = urllib.parse.urlsplit(url)
        query = dict(urllib.parse.parse_qsl(parts.query))
        path = parts.path.removeprefix(peer_call.TICKETS_PATH)
        if path == "":
            return 200, asyncio.run(relay_home.list_tickets(CALLER))
        if path == "/held":
            if not hasattr(relay_home, "held"):
                return 404, {"detail": {"code": "ticket_unknown"}}
            return 200, asyncio.run(relay_home.held(CALLER, query["reader"], query.get("since")))
        return 200, asyncio.run(relay_home.show(CALLER, path.removeprefix("/"), query["reader"]))

    def call_peer(url, payload, timeout):
        state["calls"].append(url.removeprefix(PEER_URL).split("?")[0])
        return answer(url)

    monkeypatch.setattr(guard_command, "run_command", run_command)
    monkeypatch.setattr(peer_call, "_call_peer", call_peer)
    return state


def _long_ticket(number: int) -> str:
    """A ticket kept outside every boundary, held by the caller's tab, with `LINES_PER_TICKET` lines by 3 writers."""
    ticket = outside_ticket(title=f"Ticket {number}", holder=relay_judgement.tab_of(CALLER, HOLDER))
    holder_tab, holder_title = relay_judgement.writer_name(CALLER, HOLDER, "AP")
    writers = [ticket_entry.Writer(holder_tab, holder_title, ""), ticket_entry.Writer("ses_b", "notes", "projects/B")]
    for line in range(LINES_PER_TICKET - 1):
        entry = ticket_entry.make_entry(ticket_entry.ADDED, writers[line % 2], f"step {line}", at=ticket_service.now())
        ticket_file.append(ticket_service.paths.TICKETS_DIR, ticket, entry)
    return ticket


def test_the_list_asks_the_other_machine_once_and_it_judges_only_the_lines_the_list_shows(company):
    tickets = [_long_ticket(number) for number in range(TICKET_COUNT)]
    answer = run(ticket_held.held_by(HOLDER, None))
    assert sorted(item["id"] for item in answer["tickets"]) == sorted(tickets) and answer["peer_unreachable"] == []
    assert len(company["judged"]) <= TICKET_COUNT * JUDGED_PER_TICKET
    assert len(company["calls"]) == 1
