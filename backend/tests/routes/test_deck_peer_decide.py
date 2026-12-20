"""The operator decides a proposal of the other machine from this machine's screen (`POST /deck/operator/peers/{machine}/decide`): carried to that machine
(`POST /agent-messages/deck/decide`), written in its book as the operator who used this screen, the tab that put the proposal forward told by the machine that holds it.
This process plays both machines (the other is this app reached from the peer's address through the replaced network call), as `test_deck_peer_routes.py` does."""
from __future__ import annotations

import json
import urllib.error
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient

from backend.deck.doors import peer_carry
from backend.peers import decided_store, peer_call, peer_health
from backend.tests.deck.deck_env import deck_env, made_before_the_rule, make_tree, wait_for  # noqa: F401

PEER_ADDRESS = "203.0.113.9"
PEER_URL = "http://company.test:8766"
DECIDE = peer_carry.PEER_DECIDE_PATH
SUMMARY = "puts the map screen under the project"
TEXTS = {"reason": "the map is missing", "summary": SUMMARY, "context": "the operator: we need a map", "since_last": "last", "now_state": "now", "if_passed": "then"}
NOTE = "go, but keep the legend small"


@pytest.fixture
def machines(deck_env, monkeypatch):
    """This machine (`home`) knows the other (`company`); the other machine's backend is this app called from the peer's address (`state["calls"]`: every call, as (method, path);
    `state["down"]`: raised instead of answering; `state["old"]`: answers as a version that has no such door; `state["tell"]`: what the other machine says the carried decision was, when it is asked back)."""
    state = {"calls": [], "down": None, "old": False, "tell": None}
    deck_env.guard.configure(machine_name="home", agent_message_peers={"company": {"url": PEER_URL, "address": PEER_ADDRESS}})
    other = TestClient(deck_env.client.app, client=(PEER_ADDRESS, 50000))

    def call_peer(url, payload, timeout):
        path = url.removeprefix(PEER_URL)
        state["calls"].append(("POST" if payload is not None else "GET", path))
        if state["down"] is not None:
            raise state["down"]
        if state["old"] and payload is not None:
            return 404, {"detail": "Not Found"}
        answer = other.post(path, json=payload) if payload is not None else other.get(path)
        return answer.status_code, answer.json()

    monkeypatch.setattr(peer_call, "_call_peer", call_peer)
    monkeypatch.setattr(peer_health, "tailnet_peers", SimpleNamespace(peer_status=lambda address: {"online": None, "last_seen": None}))
    deck_env.other = other
    deck_env.state = state
    return deck_env


def _forward(env, tab: str = "ses_deck") -> tuple[int, list[int]]:
    ids = make_tree(env)
    rows = []
    for title in ("Map screen", "Legend"):
        put = env.client.post("/deck/proposals/personal/rows", json={"tab": tab, "proposal": "map", **TEXTS, "fields": {
            "level": "task", "parent_id": ids["project"], "title": title, "assignee": "me", "owner": "me", "due": "2099-12-10", "done_condition": "it works"}})
        assert put.status_code == 200, put.text
        rows.append(put.json()["item"]["id"])
    return put.json()["proposal"], rows


def _states(env) -> dict[str, str]:
    rows = env.screen.get("/deck/operator/items", params={"book": "personal"}).json()["books"][0]["items"]
    return {row["title"]: row["state"] for row in rows}


def _record(env, item: int) -> list[dict]:
    return env.screen.get(f"/deck/operator/items/personal/{item}/record").json()["events"]


def _carry(env, **body):
    return env.screen.post("/deck/operator/peers/company/decide", json=body)


def test_the_decision_is_carried_asked_back_and_written_in_the_book_as_the_operator_of_that_screen_with_the_tab_told(machines):
    proposal, rows = _forward(machines)
    done = _carry(machines, kind="decide", book="personal", proposal=proposal, note=f"  {NOTE}  ")
    calls = list(machines.state["calls"])
    assert done.status_code == 200, done.text
    assert (done.json()["settled"], done.json()["left"], done.json()["told"], done.json()["machine"]) == (2, 0, ["ses_deck"], "company")
    assert _states(machines)["Map screen"] == "todo"
    # carried once, and asked back once (the other machine asks the carrying one before it writes)
    assert calls[0] == ("POST", DECIDE)
    assert [method for method, _ in calls] == ["POST", "GET"] and calls[1][1].startswith(f"{peer_carry.PEER_DECIDED_PATH}/")
    for row in rows:
        lines = _record(machines, row)
        assert {line["writer_id"] for line in lines if line["kind"] == "noted"} == {"operator@company"}
        assert [line["payload"] for line in lines if line["kind"] == "noted"] == [{"proposal": "map", "decision": "decided", "note": NOTE}]
        assert all(line["writer_kind"] == "human" for line in lines if line["writer_id"] == "operator@company")
    assert wait_for(lambda: len(machines.typed) == 1)
    assert machines.typed[0][0] == "ses_deck" and f"操作者が提案『{SUMMARY}』を通した: {NOTE}" in machines.typed[0][1]


def test_one_entry_is_decided_and_a_proposal_is_taken_back_with_the_sentence_the_same_way(machines):
    proposal, rows = _forward(machines)
    entry = next(one for one in machines.screen.get("/deck/operator/your-turn").json()["proposals"] if "machine" not in one)["entries"][0]["id"]
    one = _carry(machines, kind="entry", book="personal", proposal=proposal, entry=entry)
    assert one.status_code == 200 and (one.json()["settled"], one.json()["left"]) == (1, 1)
    back = _carry(machines, kind="withdraw", book="personal", proposal=proposal, note="not now")
    assert back.status_code == 200 and back.json()["taken"] == 1, back.text
    assert [line["payload"]["note"] for line in _record(machines, rows[1]) if line["kind"] == "noted"] == ["not now"]
    assert wait_for(lambda: any("not now" in text for _, text in machines.typed))


def test_a_row_of_no_proposal_is_confirmed_by_the_carried_decision(machines):
    ids = make_tree(machines)
    put = machines.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Loose", "assignee": "me", "state": "provisional", "owner": "me",
        "due": "2099-12-10", "done_condition": "it works", "estimate_head_pct": 0.1}})
    assert put.status_code == 200, put.text
    item = put.json()["item"]["id"]
    done = _carry(machines, kind="confirm", book="personal", item=item)
    assert done.status_code == 200 and done.json()["item"]["state"] == "todo", done.text


def test_a_refusal_of_the_other_machine_comes_back_as_it_gave_it_row_by_row_and_the_entries_that_pass_are_decided_alone(machines):
    ids = make_tree(machines)
    made = {}
    whole = {"assignee": "me", "owner": "me", "due": "2099-12-10", "done_condition": "it works"}
    for title in ("Fine", "Bare"):
        put = machines.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "map", **TEXTS, "fields": {
            "level": "task", "parent_id": ids["project"], "title": title, **whole}})
        assert put.status_code == 200, put.text
        made[title] = put.json()
    made_before_the_rule(machines, "Bare", "assignee")
    proposal = made["Bare"]["proposal"]
    (bundle,) = [one for one in machines.screen.get("/deck/operator/your-turn").json()["proposals"] if "machine" not in one]
    refused = _carry(machines, kind="decide", book="personal", proposal=proposal, note=NOTE)
    assert refused.status_code == 400, refused.text
    detail = refused.json()["detail"]
    code = next(code for code in detail["params"]["codes"] if code.startswith("missing_field"))
    bare = next(entry for entry in bundle["entries"] if entry["item"]["title"] == "Bare")
    # the same refusal the proposal's own machine gives its screen: the codes and the rows (the book, the row and the entry) it names
    assert detail["code"] == "deck_refused" and detail["params"]["rows"][code] == [f"personal#{bare['item']['id']} 項目 {bare['id']}"]
    assert detail["params"]["machine"] == "company"
    assert _states(machines) == {**_states(machines), "Fine": "provisional", "Bare": "provisional"} and machines.typed == []
    fine = next(entry for entry in bundle["entries"] if entry["item"]["title"] == "Fine")
    passed = _carry(machines, kind="entry", book="personal", proposal=proposal, entry=fine["id"])
    assert passed.status_code == 200 and (passed.json()["settled"], passed.json()["left"]) == (1, 1)
    missing = _carry(machines, kind="decide", book="personal", proposal=999)
    own_missing = machines.screen.post("/deck/operator/proposals/personal/999/decide", json={})
    assert missing.status_code == own_missing.status_code == 404
    assert missing.json()["detail"]["code"] == own_missing.json()["detail"]["code"] and missing.json()["detail"]["params"]["codes"] == own_missing.json()["detail"]["params"]["codes"]


def test_a_machine_that_does_not_answer_is_told_to_the_screen_and_nothing_is_written(machines):
    proposal, rows = _forward(machines)
    machines.state["down"] = urllib.error.URLError("no route")
    done = _carry(machines, kind="decide", book="personal", proposal=proposal, note=NOTE)
    assert done.status_code == 504
    detail = done.json()["detail"]
    assert detail["code"] == "deck_peer_no_answer" and detail["params"]["machine"] == "company" and detail["params"]["sent"] is False
    assert "答えません" in detail["message"]
    assert _states(machines)["Map screen"] == "provisional" and machines.typed == []
    # nothing is kept for later: the row written down for the ask-back is forgotten when the call never left
    assert not any(decided_store.PEER_DECIDED_DIR.glob("*.json")) if decided_store.PEER_DECIDED_DIR.is_dir() else True


def test_a_call_that_left_and_got_no_answer_says_so_for_the_screen_to_read_again(machines):
    proposal, _ = _forward(machines)
    machines.state["down"] = TimeoutError("read timed out")
    done = _carry(machines, kind="decide", book="personal", proposal=proposal)
    assert done.status_code == 504 and done.json()["detail"]["params"]["sent"] is True


def test_a_machine_of_a_version_with_no_such_door_is_told_as_old(machines):
    proposal, _ = _forward(machines)
    machines.state["old"] = True
    done = _carry(machines, kind="decide", book="personal", proposal=proposal)
    assert done.status_code == 409 and done.json()["detail"]["code"] == "deck_peer_version_old"
    assert "向こうの版が古い" in done.json()["detail"]["message"]


def test_a_machine_that_is_not_in_the_settings_is_not_asked(machines):
    done = machines.screen.post("/deck/operator/peers/nowhere/decide", json={"kind": "decide", "book": "personal", "proposal": 1})
    assert done.status_code == 404 and done.json()["detail"]["code"] == "deck_unknown_machine" and machines.state["calls"] == []


def test_the_door_takes_nothing_from_a_machine_that_did_not_carry_the_decision(machines):
    proposal, _ = _forward(machines)
    body = {"decision_id": "0" * 32, "kind": "decide", "book": "personal", "proposal": proposal, "entry": None, "item": None, "note": ""}
    forged = machines.other.post(DECIDE, json=body)
    assert forged.status_code == 403 and forged.json()["detail"]["code"] == "deck_peer_unverified"
    assert _states(machines)["Map screen"] == "provisional"
    # what the carrying machine wrote is what it answers: a decision written for another sentence is not the one that was carried
    decided_store.keep("1" * 32, peer="company", kind="decide", book="personal", proposal=proposal, entry=None, item=None, note="one thing")
    other_note = machines.other.post(DECIDE, json={**body, "decision_id": "1" * 32, "note": "another"})
    assert other_note.status_code == 403 and other_note.json()["detail"]["code"] == "deck_peer_unverified"
    # a row written for another machine is not answered to this one
    decided_store.keep("2" * 32, peer="elsewhere", kind="decide", book="personal", proposal=proposal, entry=None, item=None, note="")
    assert machines.other.get(f"{peer_carry.PEER_DECIDED_PATH}/{'2' * 32}").status_code == 404
    assert _states(machines)["Map screen"] == "provisional"


def test_the_door_answers_the_configured_machine_only_and_a_machine_not_trusted_is_refused(machines):
    proposal, _ = _forward(machines)
    body = {"decision_id": "3" * 32, "kind": "decide", "book": "personal", "proposal": proposal, "note": ""}
    stranger = TestClient(machines.client.app, client=("198.51.100.7", 50000))
    assert stranger.post(DECIDE, json=body).status_code == 403
    assert machines.client.post(DECIDE, json=body).status_code == 403
    assert stranger.get(f"{peer_carry.PEER_DECIDED_PATH}/{'3' * 32}").status_code == 403
    machines.guard.configure(machine_name="home", agent_message_peers={"company": {"url": PEER_URL, "address": PEER_ADDRESS, "operator_said": False}})
    distrusted = _carry(machines, kind="decide", book="personal", proposal=proposal)
    assert distrusted.status_code == 403 and distrusted.json()["detail"]["code"] == "deck_peer_not_trusted"
    assert _states(machines)["Map screen"] == "provisional"


def test_a_book_inside_a_boundary_is_never_written_from_the_other_machine(machines):
    proposal, _ = _forward(machines)
    machines.state["calls"].clear()
    done = _carry(machines, kind="decide", book="company", proposal=proposal)
    assert done.status_code == 403 and done.json()["detail"]["code"] == "deck_peer_book_not_given"
    unknown = _carry(machines, kind="decide", book="no-such-book", proposal=1)
    assert unknown.status_code == 403 and unknown.json()["detail"]["code"] == "deck_peer_book_not_given"


def test_a_body_of_another_shape_is_refused_and_the_door_is_closed_to_a_tab(machines):
    for body in ({"decision_id": "4" * 32, "kind": "other", "book": "personal"}, {"decision_id": "4" * 32, "kind": "decide", "book": "personal"},
                 {"decision_id": "4" * 32, "kind": "entry", "book": "personal", "proposal": 1}, {"decision_id": "4" * 32, "kind": "confirm", "book": "personal", "proposal": 1, "item": 2}):
        decided_store.keep("4" * 32, peer="company", kind=body["kind"], book="personal", proposal=body.get("proposal"), entry=None, item=body.get("item"), note="")
        bad = machines.other.post(DECIDE, json=body)
        assert bad.status_code == 400 and bad.json()["detail"]["code"] == "deck_peer_bad_decision", (body, bad.text)
    assert json.dumps(machines.state["calls"]).count("operator") == 0
