"""An addition the check of its text refused holds back the tab's next `pass`, `ask` and `close` of that ticket until an
addition of its goes through, so that a ticket does not move on without the line the tab meant to leave in it. The line is
drawn by the machine that keeps the ticket, and for a text the check of the sending machine refused, by that machine too."""
from __future__ import annotations

import sys
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.routes import tickets as ticket_routes
from backend.tests.async_run import run
from backend.tests.tickets.samples import FAKE_GUARD, PEER_ADDRESS, outside_ticket, relay_env  # noqa: F401
from backend.tests.tickets.samples import ticket_env  # noqa: F401
from backend.tickets import ticket_file, ticket_index, ticket_operator, ticket_pass, ticket_service

REMOTE = "home-261119-07"       # kept on `home`; for the machine `company`, a ticket of the other machine

#: What a tab does to a ticket after its addition, by the command's name
COMMANDS = {
    "pass": lambda tab, ticket: ticket_pass.pass_ticket(tab, ticket, "slides"),
    "ask": lambda tab, ticket: ticket_service.ask(tab, ticket, "decide", "A or B?", "A", due="2099-12-31"),
    "close": lambda tab, ticket: ticket_service.close(tab, ticket, "done"),
}


@pytest.fixture
def delivered(monkeypatch):
    """What was typed to which tab; every tab is reachable and takes what is typed."""
    typed: list[tuple[str, str]] = []

    async def deliver(tab_id, text):
        typed.append((tab_id, text))
        return {"ok": True}

    monkeypatch.setattr(ticket_pass, "deliver_or_keep", deliver)
    monkeypatch.setattr(ticket_pass, "tab_reachable", AsyncMock(return_value=True))
    monkeypatch.setattr(ticket_pass, "hand_over_work", AsyncMock())
    return typed


def _ticket() -> str:
    return run(ticket_service.open_ticket("ses_a", "Title", "Request", operator_said=False))["id"]


def _detail(coroutine) -> tuple[int, dict]:
    with pytest.raises(HTTPException) as refused:
        run(coroutine)
    return refused.value.status_code, refused.value.detail


def _code(coroutine) -> str:
    return _detail(coroutine)[1]["code"]


def _refused_add(env, tab: str, ticket: str, *, status: int = 1) -> str:
    """The tab's addition that the write check does not let through (the check lets everything through afterwards)."""
    env.guard.use("write", write={"status": status})
    code = _code(ticket_service.add(tab, ticket, "what I did"))
    env.guard.answer(write={"status": 0})
    return code


def _state(env, ticket: str):
    return ticket_index.get(ticket), ticket_file.read(env.tickets, ticket)


# --- on the machine that keeps the ticket, for its own tabs ---


@pytest.mark.parametrize("status, code", [(1, "ticket_refused"), (2, "ticket_check_failed")])
@pytest.mark.parametrize("command", COMMANDS)
def test_after_a_refused_addition_the_tabs_command_is_refused_and_the_ticket_is_as_it_was(ticket_env, delivered, command,
                                                                                          status, code):
    ticket = _ticket()
    assert _refused_add(ticket_env, "ses_a", ticket, status=status) == code
    before = _state(ticket_env, ticket)
    http_status, detail = _detail(COMMANDS[command]("ses_a", ticket))
    assert (http_status, detail["code"], detail["params"]) == (409, "ticket_add_refused", {"id": ticket})
    assert detail["message"] == (f"その票への書き足しが断られたままです。 理由を直して add を打ち直してから {command} "
                                 f"してください: {ticket}")
    assert _state(ticket_env, ticket) == before and delivered == []


@pytest.mark.parametrize("command", COMMANDS)
def test_once_an_addition_of_the_tab_goes_through_its_command_passes(ticket_env, delivered, command):
    ticket = _ticket()
    _refused_add(ticket_env, "ses_a", ticket)
    run(ticket_service.add("ses_a", ticket, "what I did, said another way"))
    assert run(COMMANDS[command]("ses_a", ticket))["ok"] is True


def test_the_refusal_of_another_tabs_addition_does_not_hold_this_tab_back(ticket_env, delivered):
    ticket = _ticket()
    _refused_add(ticket_env, "ses_b", ticket)
    assert run(ticket_pass.pass_ticket("ses_a", ticket, "ses_c"))["to"] == "ses_c"


def test_an_addition_of_another_tab_does_not_clear_this_tabs_refusal(ticket_env, delivered):
    ticket = _ticket()
    _refused_add(ticket_env, "ses_a", ticket)
    run(ticket_service.add("ses_b", ticket, "a line of mine"))
    assert _code(ticket_pass.pass_ticket("ses_a", ticket, "ses_c")) == "ticket_add_refused"


def test_the_refusal_on_another_ticket_does_not_hold_this_ticket_back(ticket_env, delivered):
    refused, other = _ticket(), _ticket()
    _refused_add(ticket_env, "ses_a", refused)
    assert run(ticket_pass.pass_ticket("ses_a", other, "ses_c"))["id"] == other


def test_a_question_may_still_be_taken_back_while_an_addition_stands_refused(ticket_env):
    ticket = _ticket()
    run(COMMANDS["ask"]("ses_a", ticket))
    _refused_add(ticket_env, "ses_a", ticket)
    assert run(ticket_service.withdraw("ses_a", ticket, "answered in the chat"))["status"] == "open"


def test_the_operator_hands_a_ticket_over_whatever_was_refused(ticket_env, delivered):
    ticket = _ticket()
    _refused_add(ticket_env, "ses_a", ticket)
    ticket_index.put(ticket, ticket_index.get(ticket)._replace(holder=""))
    assert run(ticket_operator.hand_to(ticket, "ses_b"))["to"] == "ses_b"


def test_only_an_addition_is_remembered_not_a_refused_question(ticket_env, delivered):
    ticket = _ticket()
    ticket_env.guard.use("write", write={"status": 1})
    assert _code(COMMANDS["ask"]("ses_a", ticket)) == "ticket_refused"
    assert run(ticket_pass.pass_ticket("ses_a", ticket, "ses_c"))["to"] == "ses_c"


# --- a tab of the other machine, refused by the machine that keeps the ticket ---


def _from_the_peer(client: TestClient, ticket: str, door: str, session: str = "ses_x", **body):
    return client.post(f"/agent-messages/tickets/{ticket}/{door}",
                       json={"from_session": session, "from_title": "notes", **body})


@pytest.fixture
def home(relay_env):
    """This machine is `home` and keeps the tickets; `door` is called by the machine `company`."""
    relay_env.configure("home", "company")
    app = FastAPI()
    app.include_router(ticket_routes.router)
    relay_env.door = TestClient(app, client=(PEER_ADDRESS, 50000))
    return relay_env


def _refused_relayed_add(home, ticket: str) -> None:
    home.guard.use("write", write={"status": 1})
    answer = _from_the_peer(home.door, ticket, "entries", text="what I did")
    assert answer.json()["detail"]["code"] == "ticket_refused"
    home.guard.answer(write={"status": 0})


@pytest.mark.parametrize("door, body", [("pass", {"to_machine": "home", "to": "slides"}), ("close", {"text": "done"})])
def test_a_relayed_command_after_a_refused_relayed_addition_is_refused_until_an_addition_goes_through(home, door, body):
    ticket = outside_ticket()
    _refused_relayed_add(home, ticket)
    before = _state(home, ticket)
    answer = _from_the_peer(home.door, ticket, door, **body)
    assert (answer.status_code, answer.json()["detail"]["code"]) == (409, "ticket_add_refused")
    assert _state(home, ticket) == before and home.typed == []
    assert _from_the_peer(home.door, ticket, "entries", text="said another way").status_code == 200
    assert _from_the_peer(home.door, ticket, door, **body).status_code == 200


def test_the_refusal_of_a_relayed_addition_holds_back_that_tab_only(home):
    ticket = outside_ticket()
    _refused_relayed_add(home, ticket)
    assert run(ticket_pass.pass_ticket("ses_a", ticket, "ses_b"))["to"] == "ses_b"
    assert _from_the_peer(home.door, ticket, "close", session="ses_y", text="done").status_code == 200


# --- a text the check of the sending machine refuses, which never reaches the machine that keeps the ticket ---


@pytest.fixture
def company(relay_env):
    """This machine is `company` and judges what leaves it: `judge(status)` sets what the check answers from here on."""
    check = [sys.executable, str(FAKE_GUARD), "message", str(relay_env.guard.rules_file), "--text", "{file}"]

    def judge(status: int) -> None:
        relay_env.guard.answer(message={"status": status})

    relay_env.configure("company", "home", agent_message_check=check)
    app = FastAPI()
    app.include_router(ticket_routes.router)
    relay_env.client = TestClient(app)
    relay_env.judge = judge
    return relay_env


def _typed(company, door: str, sender: str = "ses_a", ticket: str = REMOTE, **data):
    return company.client.post(f"/tickets/{ticket}/{door}", data={"from": sender, **data})


@pytest.mark.parametrize("status, code", [(1, "agent_message_refused"), (None, "agent_message_check_failed")])
@pytest.mark.parametrize("door, data", [("pass", {"to": "slides"}), ("close", {})])
def test_after_an_addition_refused_before_it_left_the_command_is_not_carried(company, door, data, status, code):
    if status is None:
        company.configure("company", "home", agent_message_check=["/no/such/program"])
    else:
        company.judge(status)
    assert _typed(company, "entries", text="what I did").json()["detail"]["code"] == code
    answer = _typed(company, door, **data)
    assert (answer.status_code, answer.json()["detail"]["code"]) == (409, "ticket_add_refused")
    assert company.carried == []


def test_an_addition_that_reaches_the_home_lets_the_commands_be_carried_again(company):
    company.judge(1)
    _typed(company, "entries", text="what I did")
    company.judge(0)
    assert _typed(company, "entries", text="said another way").status_code == 200
    assert _typed(company, "pass", to="slides").status_code == 200
    assert [url.rsplit("/", 1)[1] for url, _payload in company.carried] == ["entries", "pass"]


@pytest.mark.parametrize("answer", [(403, {"detail": {"code": "ticket_refused", "message": "no"}}), TimeoutError("late")])
def test_an_addition_the_home_did_not_take_leaves_the_refusal_standing(company, answer):
    company.judge(1)
    _typed(company, "entries", text="what I did")
    company.judge(0)
    company.peer_says["/entries"] = answer
    assert _typed(company, "entries", text="said another way").status_code != 200
    assert _typed(company, "pass", to="slides").json()["detail"]["code"] == "ticket_add_refused"
    assert [url.rsplit("/", 1)[1] for url, _payload in company.carried] == ["entries"]


def test_a_refusal_before_leaving_holds_back_that_tab_and_that_ticket_only(company):
    company.judge(1)
    _typed(company, "entries", text="what I did")
    company.judge(0)
    assert _typed(company, "pass", sender="ses_b", to="slides").status_code == 200
    assert _typed(company, "pass", ticket="home-261119-08", to="slides").status_code == 200
