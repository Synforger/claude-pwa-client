"""`backend/tab_status/ticket_facts.py`: the tickets a tab holds on this machine and the other, without the guard."""
from __future__ import annotations

from datetime import datetime, timezone

import backend.tab_status.ticket_facts as ticket_facts
from backend.cli import tab_status as tab_status_cli
from backend.tab_status.status_view import TicketFacts, tickets_view
from backend.tests.async_run import run
from backend.tests.tickets.samples import outside_ticket, relay_env  # noqa: F401
from backend.tests.tickets.samples import ticket_env  # noqa: F401
from backend.tickets import ticket_file, ticket_index, ticket_peer_count


def _read(tab: str = "ses_a"):
    return run(ticket_facts.read_ticket_facts(tab))


def _last_at(folder, ticket: str) -> str:
    return ticket_file.read(folder, ticket)[-1]["at"]


def test_the_held_tickets_that_are_not_closed_come_with_state_due_day_and_last_time(ticket_env):
    mine, closed = outside_ticket(), outside_ticket()
    outside_ticket(holder="ses_b")
    ticket_index.put(closed, ticket_index.get(closed)._replace(status="closed"))
    ticket_index.put(mine, ticket_index.get(mine)._replace(due="2030-01-01"))
    assert _read() == ([TicketFacts("open", "2030-01-01", _last_at(ticket_env.tickets, mine))], [])
    assert len(_read("ses_b")[0]) == 1 and _read("ses_c") == ([], [])


def test_the_guard_is_not_asked_about_any_line(ticket_env):
    outside_ticket()
    ticket_env.guard.use("read", "covers", read={"status": 1}, covers={"status": 1})
    assert len(_read()[0]) == 1 and ticket_env.guard.calls() == []


def test_a_ticket_whose_place_is_not_known_is_counted_without_its_last_time(ticket_env):
    ticket = outside_ticket()
    ticket_index.put(ticket, ticket_index.get(ticket)._replace(place_key="0" * 16))
    assert _read() == ([TicketFacts("open", None, None)], [])


def _row(holder: str, **fields) -> dict:
    return {"id": "company-1", "holder": holder, "status": "open", "due": None, **fields}


def _patrol_looked(relay_env) -> None:
    """The patrol of the other machine's list has looked once; what it asked is then forgotten."""
    run(ticket_peer_count.look_once())
    relay_env.carried.clear()


def test_the_tickets_of_the_other_machine_are_counted_from_its_list(relay_env):
    relay_env.peer_says["/agent-messages/tickets"] = (200, {"tickets": [
        _row("ses_a", due="2030-01-02", last_tab_at="2030-01-01T00:00:00+00:00"),
        _row("ses_a", status="waiting"),                    # a machine that does not give the last time yet
        _row("ses_a", status="closed"), _row("ses_b")]})
    _patrol_looked(relay_env)
    assert _read() == ([TicketFacts("open", "2030-01-02", "2030-01-01T00:00:00+00:00"),
                        TicketFacts("waiting", None, None)], [])


def test_a_machine_that_gives_no_list_is_named_and_the_own_tickets_still_counted(relay_env):
    outside_ticket()
    relay_env.peer_says["/agent-messages/tickets"] = relay_env.down
    _patrol_looked(relay_env)
    facts, unanswered = _read()
    assert len(facts) == 1 and unanswered == ["company"]


def test_the_patrols_last_list_is_counted_and_the_other_machine_is_not_asked(relay_env):
    relay_env.peer_says["/agent-messages/tickets"] = (200, {"tickets": [_row("ses_a", due="2030-01-02")]})
    _patrol_looked(relay_env)
    assert _read() == ([TicketFacts("open", "2030-01-02", None)], [])
    assert relay_env.carried == []


def test_a_machine_the_patrol_has_no_list_of_is_not_counted_and_not_asked(relay_env):
    outside_ticket()
    facts, unanswered = _read()
    assert (len(facts), unanswered, relay_env.carried) == (1, ["company"], [])
    relay_env.peer_says["/agent-messages/tickets"] = relay_env.down
    _patrol_looked(relay_env)
    facts, unanswered = _read()
    assert unanswered == ["company"] and relay_env.carried == []
    line = tab_status_cli.tickets_line(tickets_view(facts, unanswered, datetime.now().date(), datetime.now(timezone.utc)))
    assert line.endswith("(not counted, no answer from: company)")
