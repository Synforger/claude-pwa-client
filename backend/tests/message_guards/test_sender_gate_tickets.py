"""The line of a ticket's pass is guarded like a message; what the operator does with a ticket is not."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from backend.tests.async_run import run
from backend.tests.tickets.samples import answered_ticket, delivery_env, outside_ticket, relay_env  # noqa: F401
from backend.tests.tickets.samples import ticket_env, write_config  # noqa: F401
from backend.tickets import answer_delivery, relay_home, ticket_file, ticket_index, ticket_operator, ticket_pass, ticket_service

CODE = "agent_message_sender_not_allowed"


def _only(*senders: str) -> dict:
    return {"agent_message_receivers": {"ses_b": {"senders": list(senders), "refusal": "send it to the coordinator tab"}}}


@pytest.fixture
def guarded(ticket_env, monkeypatch):
    """`ses_b` takes lines from `ses_c` only; what was typed into which tab is in the list."""
    write_config(monkeypatch, ticket_env.root, machine_name="home", **_only("ses_c"))
    typed: list[str] = []

    async def deliver(tab_id, text):
        typed.append(tab_id)
        return {"ok": True}

    monkeypatch.setattr(ticket_pass, "deliver_or_keep", deliver)
    monkeypatch.setattr(ticket_pass, "tab_reachable", AsyncMock(return_value=True))
    return ticket_env, typed


def _code(coroutine) -> str:
    with pytest.raises(HTTPException) as refused:
        run(coroutine)
    return refused.value.detail["code"]


def _ticket(opener: str = "ses_a") -> str:
    return run(ticket_service.open_ticket(opener, "Title", "Request", operator_said=False))["id"]


def test_a_pass_from_a_tab_that_is_not_named_is_refused_and_the_ticket_stays(guarded):
    env, typed = guarded
    ticket = _ticket()
    before = ticket_file.read(env.tickets, ticket)
    assert _code(ticket_pass.pass_ticket("ses_a", ticket, "ses_b")) == CODE
    assert typed == [] and ticket_index.get(ticket).holder == "ses_a"
    assert ticket_file.read(env.tickets, ticket) == before


def test_a_pass_from_a_named_tab_goes_through(guarded):
    _env, typed = guarded
    ticket = _ticket("ses_c")
    assert run(ticket_pass.pass_ticket("ses_c", ticket, "ses_b"))["to"] == "ses_b"
    assert typed == ["ses_b"]


def test_the_operator_hands_a_ticket_to_the_guarded_tab(guarded):
    _env, typed = guarded
    ticket = _ticket()
    ticket_index.put(ticket, ticket_index.get(ticket)._replace(holder=""))
    assert run(ticket_operator.hand_to(ticket, "ses_b"))["to"] == "ses_b"
    assert typed == ["ses_b"]


def test_the_operator_s_answer_reaches_the_guarded_tab(delivery_env, monkeypatch):
    write_config(monkeypatch, delivery_env.root, machine_name="home", **_only())
    run(answer_delivery.deliver(answered_ticket(delivery_env, holder="ses_b")))
    assert [tab for tab, _text in delivery_env.typed] == ["ses_b"]


@pytest.mark.parametrize("from_machine, named", [("company", "company:ses_x"), ("home", "ses_a")])
def test_the_line_the_other_machine_asks_to_be_typed_is_guarded_by_the_tab_that_passed(relay_env, from_machine, named):
    session = named.rpartition(":")[2]

    def notify():
        return relay_home.notify("company", {"accounts": None}, "company-261119-01", "ses_b", from_machine, session, "t")

    relay_env.configure(**_only())
    assert _code(notify()) == CODE
    assert relay_env.typed == []
    relay_env.configure(**_only(named))
    assert run(notify())["to"] == "ses_b"
    assert [tab for tab, _text in relay_env.typed] == ["ses_b"]


def test_a_tab_of_the_other_machine_passing_a_ticket_kept_here_is_guarded(relay_env):
    relay_env.configure(**_only())
    ticket = outside_ticket()
    assert _code(ticket_pass.pass_from_peer("company", "ses_x", "notes", ticket, "home", "ses_b")) == CODE
    assert relay_env.typed == [] and ticket_index.get(ticket).holder == "ses_a"
    relay_env.configure(**_only("company:ses_x"))
    assert run(ticket_pass.pass_from_peer("company", "ses_x", "notes", ticket, "home", "ses_b"))["to"] == "home:ses_b"
