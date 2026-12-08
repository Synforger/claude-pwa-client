"""`backend/tab_status/operator_facts.py`: the tickets of any tab that wait for the operator, on both machines, judged by
the guard for the asking tab."""
from __future__ import annotations

import threading

import backend.tab_status.operator_facts as operator_facts
from backend.peers import peer_call
from backend.routes.agent_messages import HIDDEN_SENDER
from backend.tab_status.operator_view import OperatorTicket
from backend.tab_status.ticket_facts import machine_lists
from backend.tests.async_run import run
from backend.tests.tickets.samples import asked_at_of, relay_env, waiting_ticket, write_config  # noqa: F401
from backend.tests.tickets.samples import ticket_env  # noqa: F401
from backend.tickets import ticket_index, ticket_peer_count, ticket_service


def _read(tab: str = "ses_c"):
    async def read():
        await ticket_peer_count.look_once()
        return await operator_facts.read_operator_tickets(tab, machine_lists(tab))

    return run(read())


def _secret_ticket(holder: str = "ses_b") -> str:
    ticket = run(ticket_service.open_ticket(holder, "Title", "Request", operator_said=False))["id"]
    run(ticket_service.ask(holder, ticket, "decide", "SECRET or not?", None, due="2099-12-31"))
    return ticket


def test_the_waiting_tickets_of_every_tab_are_read_and_no_others(ticket_env):
    first, second = waiting_ticket(), waiting_ticket(holder="ses_b")
    answered, closed = waiting_ticket(), waiting_ticket()
    run(ticket_service.open_ticket("ses_a", "Open", "never asked", operator_said=False))
    ticket_index.put(answered, ticket_index.get(answered)._replace(status="open"))      # = what an answer does to the row
    run(ticket_service.close("ses_a", closed, ""))
    assert _read() == ([OperatorTicket(first, True, asked_at_of(ticket_env.tickets, first), "client work"),
                        OperatorTicket(second, True, asked_at_of(ticket_env.tickets, second), "notes")], [])


def test_a_ticket_the_guard_refuses_is_neither_named_nor_timed(ticket_env):
    plain, secret = waiting_ticket(), _secret_ticket()
    ticket_env.guard.use("read", read={"refuse_containing": "SECRET"})
    tickets, _unanswered = _read()
    assert tickets == [OperatorTicket(plain, True, asked_at_of(ticket_env.tickets, plain), "client work"),
                       OperatorTicket(secret, False)]


def test_the_guard_is_run_once_for_each_waiting_ticket_with_its_title_question_and_holder(ticket_env):
    waiting_ticket()
    run(ticket_service.open_ticket("ses_a", "Open", "never asked", operator_said=False))
    ticket_env.guard.use("read")
    _read()
    [call] = ticket_env.guard.calls()
    assert call["flags"]["--to"] == "conv-ses_c"
    assert all(part in call["text"] for part in ("Title", "Request", "A or B?", "client work", "projects/AP"))


def test_a_holder_the_tab_may_not_know_hides_the_ticket(ticket_env):
    ticket = waiting_ticket(holder="ses_b")
    ticket_env.guard.use("read", read={"refuse_containing": "notes"})
    assert _read() == ([OperatorTicket(ticket, False)], [])


def test_with_no_ticket_waiting_the_guard_is_not_run(ticket_env):
    ticket_env.guard.use("read")
    assert _read() == ([], []) and ticket_env.guard.calls() == []


def test_a_check_left_out_where_the_guard_judges_messages_leaves_the_ticket_unjudged(ticket_env, monkeypatch):
    ticket = waiting_ticket()
    write_config(monkeypatch, ticket_env.root, machine_name="home", agent_message_check=["true"])
    assert _read() == ([OperatorTicket(ticket, None)], [])


def test_a_guard_that_does_not_answer_in_time_leaves_the_ticket_unjudged(ticket_env, monkeypatch):
    ticket = waiting_ticket()
    ticket_env.guard.use("read", read={"sleep": 5})
    monkeypatch.setattr(operator_facts, "JUDGE_WAIT_SEC", 0.05)
    assert _read() == ([OperatorTicket(ticket, None)], [])


def test_a_ticket_whose_place_is_not_known_is_counted_unread(ticket_env):
    ticket = waiting_ticket()
    ticket_index.put(ticket, ticket_index.get(ticket)._replace(place_key="0" * 16))
    assert _read() == ([OperatorTicket(ticket, None)], [])


ASKED_AT = "2030-01-01T00:00:00.000+00:00"


def _peer_ticket(relay_env, *, asked: dict | None = None, holder: str = "company:ses_x") -> None:
    """The other machine keeps `company-1`, which waits for the operator, and one ticket that does not."""
    relay_env.peer_says["/agent-messages/tickets"] = (200, {"tickets": [
        {"id": "company-1", "holder": holder, "status": "waiting-operator"},
        {"id": "company-2", "holder": holder, "status": "open"}]})
    line = {"tab": holder, "tab_title": "their work", "tier": ""}
    relay_env.peer_says["/agent-messages/tickets/company-1"] = (200, {"ok": True, "entries": [
        {"kind": "opened", "at": ASKED_AT, "title": "Theirs", "text": "Request", **line},
        asked or {"kind": "asked", "at": ASKED_AT, "text": "Go?", **line}]})


def test_a_waiting_ticket_of_the_other_machine_is_read_through_show(relay_env):
    _peer_ticket(relay_env)
    assert _read() == ([OperatorTicket("company-1", True, ASKED_AT, "their work @company")], [])
    assert [url.split("?")[0].rsplit("/", 1)[-1] for url, _payload in relay_env.carried] == ["tickets", "company-1"]


def test_a_ticket_of_the_other_machine_held_here_is_named_by_the_tab_here(relay_env):
    _peer_ticket(relay_env, holder="ses_b")
    assert _read()[0] == [OperatorTicket("company-1", True, ASKED_AT, "notes")]


def test_a_line_the_other_machine_hides_puts_the_ticket_outside(relay_env):
    _peer_ticket(relay_env, asked={"kind": "asked", "at": ASKED_AT, "hidden": True, "text": "-"})
    assert _read()[0] == [OperatorTicket("company-1", False)]


def test_a_writer_the_other_machine_hides_puts_the_ticket_outside(relay_env):
    _peer_ticket(relay_env, asked={"kind": "asked", "at": ASKED_AT, "text": "Go?", "tab": "company:ses_x",
                                   "tab_title": HIDDEN_SENDER, "tier": ""})
    assert _read()[0] == [OperatorTicket("company-1", False)]


def test_a_ticket_the_other_machine_does_not_show_is_counted_unread(relay_env):
    _peer_ticket(relay_env)
    relay_env.peer_says["/agent-messages/tickets/company-1"] = relay_env.down
    assert _read() == ([OperatorTicket("company-1", None)], [])


def test_a_slow_show_is_not_waited_for(relay_env, monkeypatch):
    _peer_ticket(relay_env)
    release, answered = threading.Event(), peer_call._call_peer

    def slow(url, payload, timeout):
        if "company-1" in url:
            release.wait(5)
        return answered(url, payload, timeout)

    monkeypatch.setattr(peer_call, "_call_peer", slow)
    monkeypatch.setattr(operator_facts, "SHOW_WAIT_SEC", 0.05)

    async def read():
        try:
            await ticket_peer_count.look_once()
            return await operator_facts.read_operator_tickets("ses_a", machine_lists("ses_a"))
        finally:
            release.set()           # the thread of the call ends before the loop is closed

    assert run(read()) == ([OperatorTicket("company-1", None)], [])


def test_a_machine_that_gives_no_list_is_named_and_the_own_tickets_still_read(relay_env):
    ticket = waiting_ticket()
    relay_env.peer_says["/agent-messages/tickets"] = relay_env.down
    tickets, unanswered = _read()
    assert [item.ticket for item in tickets] == [ticket] and unanswered == ["company"]
