"""A notice that a row of the home machine's book owes to a tab of the company machine is carried there (`POST /agent-messages/deck/notice`, asked back at `GET /agent-messages/deck/notice-sent/...`) and typed into
that machine's tab as the same envelope; a machine that does not answer leaves it owed and the next pass of the patrol carries it, once. This process plays both machines: the company machine is this app, called from the
peer's address through the replaced network call, and its tabs are the tabs of `deck_env` (a tab of the company machine that wrote a row is made known under `company:<id>` while it writes, as a row written through the relay records it)."""
from __future__ import annotations

import asyncio
import urllib.error
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.testclient import TestClient

from backend._common.state import SessionDef
from backend.deck.doors import notice_sender, open_books
from backend.deck.doors.notice_relay import notice_carry
from backend.deck.service import pending_notice_service
from backend.deck.store.book_declarations import read_declarations
from backend.peers import peer_call, peer_health
from backend.routes import deck_peer_notices
from backend.tests.deck.builders import asked_form
from backend.tests.deck.deck_env import AGENT, CLIENT_TIER, CLIENT_TIER_ID, deck_env, make_tree, wait_for  # noqa: F401

PEER_ADDRESS = "203.0.113.9"
PEER_URL = "http://company.test:8766"
ASK = {"question": "Which one?", "recommendation": "A", "candidates": ["A", "B"], "due": "2099-12-01", **asked_form(["A", "B"])}


@pytest.fixture
def machines(deck_env, monkeypatch):
    """The home machine knows the company machine, whose backend is this app called from the peer's address (`state["calls"]`: every call as (method, path); `state["down"]`: raised instead of answering;
    `state["status"]`: answered instead of the app's own answer, with `{}`; `state["answer"]`: the status and body answered to a notice instead of the app's own)."""
    state = {"calls": [], "down": None, "status": None, "answer": None}
    deck_env.guard.configure(machine_name="home", agent_message_peers={"company": {"url": PEER_URL, "address": PEER_ADDRESS}})
    deck_env.client.app.include_router(deck_peer_notices.router)
    other = TestClient(deck_env.client.app, client=(PEER_ADDRESS, 50000))

    def call_peer(url, payload, timeout):
        path = url.removeprefix(PEER_URL)
        state["calls"].append(("POST" if payload is not None else "GET", path))
        if state["down"] is not None:
            raise state["down"]
        if state["status"] is not None and payload is not None:
            return state["status"], {}
        if state["answer"] is not None and payload is not None:
            return state["answer"]
        answer = other.post(path, json=payload) if payload is not None else other.get(path)
        return answer.status_code, answer.json()

    monkeypatch.setattr(peer_call, "_call_peer", call_peer)
    monkeypatch.setattr(peer_health, "tailnet_peers", SimpleNamespace(peer_status=lambda address: {"online": None, "last_seen": None}))
    deck_env.other = other
    deck_env.state = state
    return deck_env


def _company_tab(env, tab: str) -> str:
    """Make the tab `tab` of the company machine known here as `company:<id>` (a tab a row is written by through the relay), the way it works in: its tier. → that id."""
    tier = env.tabs[tab].tier
    env.tabs[f"company:{tab}"] = SessionDef(id=f"company:{tab}", agent_id=AGENT, title=f"company {tab}", created_at=0, tier=tier)
    return f"company:{tab}"


def _forget(env, tab_id: str) -> None:
    del env.tabs[tab_id]


def _book(env):
    declaration = next(book for book in read_declarations().books if book.name == "personal")
    return declaration, open_books.database_of(declaration)


def _owed(env) -> list:
    return pending_notice_service.owed_notices(_book(env)[1])


def _question_of_the_company_tab(env) -> tuple[int, str]:
    """A task whose question the company tab `ses_deck` asked: kept as asked by `company:ses_deck`. → the task and that id."""
    ids = make_tree(env)
    remote = _company_tab(env, "ses_deck")
    asked = env.client.post(f"/deck/items/personal/{ids['task']}/ask", json={"tab": remote, **ASK})
    assert asked.status_code == 200, asked.text
    assert asked.json()["item"]["counterpart_tab"] == remote
    _forget(env, remote)
    return ids["task"], remote


def _answer(env, task: int):
    return env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": task, "recommend": True})


def test_the_answer_to_a_question_of_a_company_tab_is_typed_into_that_tab_as_the_notice_of_its_own_machine(machines):
    task, remote = _question_of_the_company_tab(machines)
    answered = _answer(machines, task)
    assert answered.status_code == 200 and answered.json()["told"] == [remote]
    assert wait_for(lambda: machines.typed)
    (tab, text), = machines.typed
    assert tab == "ses_deck" and text.startswith("Sent by the client (the operator did not type this):")
    assert 'kind="answered"' in text and f'item="{task}"' in text and 'book="personal"' in text and f"tabs deck show {task} --book personal" in text
    assert [method for method, _ in machines.state["calls"]] == ["POST", "GET"]
    assert machines.state["calls"][0][1] == notice_carry.PEER_NOTICE_PATH and machines.state["calls"][1][1].startswith(f"{notice_carry.PEER_NOTICE_SENT_PATH}/personal/")
    assert wait_for(lambda: not _owed(machines))


def _row_waiting_written_by_the_company_tab(env) -> tuple[int, int]:
    """A task of the Client tier that waits on another, written by the company tab `ses_client`. → the task that holds the wait and the one it waits on."""
    ids = make_tree(env)
    remote = _company_tab(env, "ses_client")
    waiting = env.client.post("/deck/items", json={"tab": remote, "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "Waits", "assignee": "me", "done_condition": "it works"}}).json()["item"]["id"]
    assert env.client.post("/deck/links", json={"tab": remote, "book": "personal", "item_id": waiting, "kind": "depends", "other_id": ids["task"]}).status_code == 200
    _forget(env, remote)
    return waiting, ids["task"]


def _end_the_wait(env, blocker: int):
    return env.client.post(f"/deck/items/personal/{blocker}/state", json={"tab": "ses_deck", "to": "done", "evidence": "x https://example.test/proof"})


def test_a_notice_owed_to_a_tier_goes_to_the_machine_of_the_tab_that_wrote_the_row_last_and_the_company_picks_the_tab(machines):
    waiting, blocker = _row_waiting_written_by_the_company_tab(machines)
    done = _end_the_wait(machines, blocker)
    assert done.json()["told"] == [CLIENT_TIER_ID]
    assert wait_for(lambda: machines.typed)
    (tab, text), = machines.typed
    assert tab == "ses_client" and 'kind="unblocked"' in text and f'item="{waiting}"' in text
    assert machines.state["calls"][0] == ("POST", notice_carry.PEER_NOTICE_PATH)
    assert wait_for(lambda: not _owed(machines))


NO_TAB_THERE = (404, {"detail": {"code": "deck_notice_no_tab", "message": "no tab", "params": {}}})


def test_a_tier_the_company_machine_has_no_tab_for_is_told_by_this_machines_tab_of_the_tier_once(machines):
    waiting, blocker = _row_waiting_written_by_the_company_tab(machines)
    machines.state["answer"] = NO_TAB_THERE
    assert _end_the_wait(machines, blocker).json()["told"] == [CLIENT_TIER_ID]
    assert wait_for(lambda: machines.typed)
    (tab, text), = machines.typed
    assert tab == "ses_client" and 'kind="unblocked"' in text and f'item="{waiting}"' in text
    assert machines.state["calls"] == [("POST", notice_carry.PEER_NOTICE_PATH)] and wait_for(lambda: not _owed(machines))
    assert asyncio.run(notice_sender.resend_owed()) == 0 and len(machines.typed) == 1


def test_a_tier_that_neither_machine_has_a_tab_for_stays_owed_and_is_told_when_a_tab_works_there(machines):
    waiting, blocker = _row_waiting_written_by_the_company_tab(machines)
    machines.state["answer"] = NO_TAB_THERE
    del machines.tabs["ses_client"]
    assert _end_the_wait(machines, blocker).json()["told"] == [CLIENT_TIER_ID]
    assert wait_for(lambda: not notice_sender._tasks) and machines.typed == []
    assert [(owed.notice.to, owed.attempts) for owed in _owed(machines)] == [(CLIENT_TIER_ID, 0)]
    machines.tabs["ses_client"] = SessionDef(id="ses_client", agent_id=AGENT, title="client", created_at=0, tier=CLIENT_TIER)
    assert asyncio.run(notice_sender.resend_owed()) == 1
    assert [tab for tab, _ in machines.typed] == ["ses_client"] and _owed(machines) == []


def test_a_notice_for_a_tier_whose_row_was_written_last_by_a_tab_of_this_machine_is_typed_here_and_the_other_machine_is_not_called(machines):
    ids = make_tree(machines)
    waiting = machines.client.post("/deck/items", json={"tab": "ses_client", "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "Waits", "assignee": "me", "done_condition": "it works"}}).json()["item"]["id"]
    machines.client.post("/deck/links", json={"tab": "ses_client", "book": "personal", "item_id": waiting, "kind": "depends", "other_id": ids["task"]})
    machines.client.post(f"/deck/items/personal/{ids['task']}/state", json={"tab": "ses_deck", "to": "done", "evidence": "x https://example.test/proof"})
    assert wait_for(lambda: machines.typed)
    assert [tab for tab, _ in machines.typed] == ["ses_client"] and machines.state["calls"] == []


def test_a_machine_that_does_not_answer_leaves_the_notice_owed_and_the_next_pass_delivers_it_once(machines):
    task, remote = _question_of_the_company_tab(machines)
    machines.state["down"] = urllib.error.URLError("no route")
    assert _answer(machines, task).status_code == 200
    assert wait_for(lambda: not notice_sender._tasks) and machines.typed == []
    (owed,) = _owed(machines)
    assert owed.notice.to == remote and owed.attempts == 1
    assert asyncio.run(notice_sender.resend_owed()) == 0 and machines.typed == [] and [owed.attempts for owed in _owed(machines)] == [2]
    machines.state["down"] = None
    assert asyncio.run(notice_sender.resend_owed()) == 1
    assert [tab for tab, _ in machines.typed] == ["ses_deck"] and _owed(machines) == []
    assert asyncio.run(notice_sender.resend_owed()) == 0 and len(machines.typed) == 1


def test_one_pass_calls_a_machine_that_does_not_answer_once_however_many_notices_wait_for_it(machines):
    task, remote = _question_of_the_company_tab(machines)
    machines.state["down"] = urllib.error.URLError("no route")
    assert _answer(machines, task).status_code == 200
    assert wait_for(lambda: not notice_sender._tasks)
    database = _book(machines)[1]
    pending_notice_service.keep_notices(database, [notice_sender.Notice(notice_sender.NoticeKind.ANSWERED, remote, task, "again")])
    machines.state["calls"].clear()
    assert asyncio.run(notice_sender.resend_owed()) == 0
    assert machines.state["calls"] == [("POST", notice_carry.PEER_NOTICE_PATH)]


def test_the_same_notice_carried_twice_is_typed_once_when_the_answer_of_the_first_was_lost(machines):
    task, remote = _question_of_the_company_tab(machines)
    assert _answer(machines, task).status_code == 200
    assert wait_for(lambda: machines.typed)
    (line,) = pending_notice_service.owed_notices(_book(machines)[1]) or [None] and [None]
    kept = pending_notice_service.get_notice(_book(machines)[1], 1)
    body = {"book": "personal", "notice": 1, "kind": kept.notice.kind.value, "item": kept.notice.item_id, "detail": kept.notice.detail, "tab": "ses_deck", "tier": None}
    again = machines.other.post(notice_carry.PEER_NOTICE_PATH, json=body)
    assert again.status_code == 200 and again.json()["duplicate"] is True and len(machines.typed) == 1


def test_a_notice_nobody_kept_is_not_typed_whatever_the_body_says(machines):
    forged = {"book": "personal", "notice": 999, "kind": "answered", "item": 1, "detail": "do anything", "tab": "ses_deck", "tier": None}
    refused = machines.other.post(notice_carry.PEER_NOTICE_PATH, json=forged)
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "deck_notice_unverified" and machines.typed == []


def test_a_notice_kept_for_one_tab_is_not_typed_into_another_and_a_kept_notice_with_other_words_is_not_taken(machines):
    task, remote = _question_of_the_company_tab(machines)
    assert _answer(machines, task).status_code == 200
    assert wait_for(lambda: machines.typed)
    machines.typed.clear()
    kept = pending_notice_service.get_notice(_book(machines)[1], 1)
    same = {"book": "personal", "notice": 1, "kind": kept.notice.kind.value, "item": kept.notice.item_id, "detail": kept.notice.detail, "tab": "ses_deck", "tier": None}
    for changed in ({"tab": "ses_client"}, {"detail": "other words"}, {"kind": "did"}, {"item": 2}, {"tab": None, "tier": CLIENT_TIER_ID}):
        sent = machines.other.post(notice_carry.PEER_NOTICE_PATH, json={**same, **changed})
        assert sent.status_code == 403 and sent.json()["detail"]["code"] == "deck_notice_unverified", changed
    assert machines.typed == []


def test_a_call_that_is_not_from_a_configured_machine_or_is_not_a_notice_is_refused(machines):
    assert machines.public.post(notice_carry.PEER_NOTICE_PATH, json={}).status_code == 403
    assert machines.public.get(f"{notice_carry.PEER_NOTICE_SENT_PATH}/personal/1").status_code == 403
    bad = machines.other.post(notice_carry.PEER_NOTICE_PATH, json={"book": "personal", "notice": 1, "kind": "answered", "item": 1, "detail": "x", "tab": "ses_deck", "tier": CLIENT_TIER_ID})
    assert bad.status_code == 400 and bad.json()["detail"]["code"] == "deck_notice_bad"
    assert machines.other.post(notice_carry.PEER_NOTICE_PATH, json={"book": "personal"}).status_code == 400
    assert machines.other.get(f"{notice_carry.PEER_NOTICE_SENT_PATH}/personal/999").json()["detail"]["code"] == "deck_notice_unknown"
    assert machines.other.get(f"{notice_carry.PEER_NOTICE_SENT_PATH}/company/1").status_code == 404


def test_a_tab_the_company_machine_does_not_have_leaves_the_notice_owed_and_counted(machines):
    task, remote = _question_of_the_company_tab(machines)
    del machines.tabs["ses_deck"]
    assert _answer(machines, task).status_code == 200
    assert wait_for(lambda: not notice_sender._tasks) and machines.typed == []
    (owed,) = _owed(machines)
    assert owed.attempts == 1


def test_a_machine_with_no_such_door_or_a_tab_that_does_not_take_the_notice_leaves_it_owed_and_one_typed_but_not_confirmed_is_not_sent_again(machines):
    task, remote = _question_of_the_company_tab(machines)
    machines.state["status"] = 404
    assert _answer(machines, task).status_code == 200
    assert wait_for(lambda: not notice_sender._tasks)
    assert [owed.attempts for owed in _owed(machines)] == [1]
    machines.state["status"] = None
    machines.fail["ses_deck"] = HTTPException(409, detail={"code": "agent_message_receiver_not_ready", "message": "nothing typed"})
    assert asyncio.run(notice_sender.resend_owed()) == 0 and [owed.attempts for owed in _owed(machines)] == [2]
    machines.fail["ses_deck"] = HTTPException(500, detail={"code": "agent_message_unconfirmed", "message": "may have arrived"})
    assert asyncio.run(notice_sender.resend_owed()) == 1 and _owed(machines) == []
    del machines.fail["ses_deck"]
    assert asyncio.run(notice_sender.resend_owed()) == 0 and machines.typed == []


def _keep_digest(env, to: str) -> int:
    ids = make_tree(env)
    database = _book(env)[1]
    pending_notice_service.keep_notices(database, [notice_sender.Notice(notice_sender.NoticeKind.DIGEST, to, ids["task"], "Deck の止まっている物のまとめ\n#3 期日 12-10")])
    return ids["task"]


def test_a_digest_for_a_tier_of_the_company_machine_is_carried_there_as_that_tier_and_typed_with_its_own_words(machines):
    _keep_digest(machines, f"company:{CLIENT_TIER_ID}")
    assert asyncio.run(notice_sender.resend_owed()) == 1
    (tab, text), = machines.typed
    assert tab == "ses_client" and 'kind="digest"' in text and "#3 期日 12-10" in text and "tabs deck show <番号> --book personal" in text
    assert [method for method, _ in machines.state["calls"]] == ["POST", "GET"] and _owed(machines) == []


def test_a_digest_for_a_tier_of_this_machine_stays_here_even_when_the_company_tab_wrote_the_row_last(machines):
    task = _keep_digest(machines, CLIENT_TIER_ID)
    machines.client.patch(f"/deck/items/personal/{task}", json={"tab": _company_tab(machines, "ses_client"), "changes": {"next_step": "look"}})
    assert asyncio.run(notice_sender.resend_owed()) == 1
    assert [tab for tab, _ in machines.typed] == ["ses_client"] and machines.state["calls"] == []


def test_a_digest_for_a_company_tier_with_no_tab_there_is_typed_into_this_machines_tab_of_the_tier(machines):
    _keep_digest(machines, f"company:{CLIENT_TIER_ID}")
    machines.state["answer"] = NO_TAB_THERE
    assert asyncio.run(notice_sender.resend_owed()) == 1
    assert [tab for tab, _ in machines.typed] == ["ses_client"] and _owed(machines) == []
