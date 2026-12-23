"""Two machines read each other's Deck for the screen: the doors under `/agent-messages/deck` give the books that have no boundary and
read only, and the screen's doors put the other machine's rows next to their own. This process plays both machines: the other machine
is this app reached from the peer's address through the replaced network call, so what it gives is what the real doors give."""
from __future__ import annotations

import urllib.error
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient

from backend.deck.doors import peer_books
from backend.peers import peer_call, peer_health, peer_health_store
from backend.tests.deck.deck_env import ask_decision, deck_env, holding_project, make_tree  # noqa: F401

PEER_ADDRESS = "203.0.113.9"
PEER_URL = "http://company.test:8766"
OTHER_ADDRESS = "198.51.100.7"
DOOR_YOUR_TURN = peer_books.PEER_YOUR_TURN_PATH
DOOR_ITEMS = peer_books.PEER_ITEMS_PATH


def _ask(env, book: str, tab: str, parent: int, title: str) -> int:
    return ask_decision(env, {"title": title, "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"], "done_condition": "decided",
                              "conclusion": "one sentence"}, tab=tab, book=book, under=parent).json()["item"]["id"]


def _company_task(env) -> int:
    """A task in the company book (inside a boundary) that a tab of the boundary made, with its goal and project."""
    goal = env.screen.post("/deck/operator/items", json={"book": "company", "fields": {
        "level": "goal", "title": "Company goal", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28", "done_condition": "x"}})
    project = env.client.post("/deck/items", json={"tab": "ses_company", "book": "company", "operator_said": True, "fields": {
        "level": "project", "for_whom": "the team", "origin": "https://example.test/talk", "parent_id": goal.json()["item"]["id"], "title": "Company project", "owner": "me", "deliverable": "a repo",
        "done_condition": "merged", "purpose": "to ship", "start_planned": "2099-12-01", "due": "2099-12-25"}}).json()["item"]["id"]
    return env.client.post("/deck/items", json={"tab": "ses_company", "book": "company", "fields": {
        "level": "task", "parent_id": project, "title": "Company task", "assignee": "me", "done_condition": "it works",
        "start_planned": "2099-12-01", "due": "2099-12-20", "estimate_head_pct": 0.1}}).json()["item"]["id"]


@pytest.fixture
def machines(deck_env, monkeypatch):
    """This machine (`home`) knows the other (`company`). The other machine's backend is this app, called from the peer's address
    (`calls` is every path asked; `state["down"]` makes a call fail as a machine that does not answer; `state["status"]` makes it
    answer with that status), and the tailnet says what `tailnet` says of it."""
    state = {"calls": [], "down": None, "status": None, "tailnet": {"online": None, "last_seen": None}}
    deck_env.guard.configure(machine_name="home", agent_message_peers={"company": {"url": PEER_URL, "address": PEER_ADDRESS}})
    other = TestClient(deck_env.client.app, client=(PEER_ADDRESS, 50000))

    def call_peer(url, payload, timeout):
        state["calls"].append(url.removeprefix(PEER_URL))
        if state["down"] is not None:
            raise state["down"]
        if state["status"] is not None:
            return state["status"], {}
        answer = other.get(url.removeprefix(PEER_URL))
        return answer.status_code, answer.json()

    monkeypatch.setattr(peer_call, "_call_peer", call_peer)
    monkeypatch.setattr(peer_health, "tailnet_peers", SimpleNamespace(peer_status=lambda address: state["tailnet"]))
    deck_env.other = other
    deck_env.state = state
    return deck_env


def test_the_screen_puts_the_other_machines_open_rows_in_the_one_order_each_marked_with_its_machine_and_its_page(machines):
    ids = make_tree(machines)
    asked = _ask(machines, "personal", "ses_deck", ids["task"], "Where?")
    turn = machines.screen.get("/deck/operator/your-turn").json()
    own, theirs = turn["open"]
    assert "machine" not in own["item"] and own["order_key"][-1] == asked
    assert theirs["item"]["machine"] == "company" and theirs["item"]["id"] == asked and theirs["order_key"] == [*own["order_key"], "company"]
    assert theirs["item"]["open_url"] == f"{PEER_URL}/?deck=item&book=personal&id={asked}"
    assert turn["peer_machines"] == ["company"] and turn["peer_unreachable"] == [] and turn["peer_down"] == {}
    assert turn["count"] == 1 and machines.state["calls"] == [DOOR_YOUR_TURN]


def test_the_answered_rows_of_the_other_machine_come_with_the_answered_ones_newest_first(machines):
    ids = make_tree(machines)
    asked = _ask(machines, "personal", "ses_deck", ids["task"], "Done there")
    machines.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": asked, "text": "no"})
    answered = machines.screen.get("/deck/operator/your-turn").json()["answered"]
    assert [entry["item"].get("machine") for entry in answered] == [None, "company"]


def test_the_list_has_a_block_for_each_machine_that_answered_with_its_books_and_its_rows_marked(machines):
    make_tree(machines)
    picture = machines.screen.get("/deck/operator/items").json()
    (block,) = picture["machines"]
    assert block["machine"] == "company" and [book["name"] for book in block["books"]] == ["personal"]
    rows = block["books"][0]["items"]
    assert {"Goal", "Project", "Task"} <= {row["title"] for row in rows} and all(row["machine"] == "company" for row in rows)
    assert all(row["open_url"].startswith(f"{PEER_URL}/?deck=item&book=personal&id=") for row in rows)
    assert "machine" not in next(row for book in picture["books"] if book["name"] == "personal" for row in book["items"])


def test_a_book_inside_a_boundary_does_not_leave_the_machine_by_any_door_it_gives(machines):
    ids = make_tree(machines)
    _ask(machines, "personal", "ses_deck", ids["task"], "Outside")
    task = _company_task(machines)
    _ask(machines, "company", "ses_company", task, "Inside")
    given_turn = machines.other.get(DOOR_YOUR_TURN).json()
    given_items = machines.other.get(DOOR_ITEMS).json()
    assert {entry["item"]["book"] for entry in given_turn["open"] + given_turn["answered"]} == {"personal"}
    assert [book["name"] for book in given_items["books"]] == ["personal"]
    assert "Company" not in str(given_turn) + str(given_items) and "Inside" not in str(given_turn) + str(given_items)
    assert set(given_turn) == {"ok", "machine", "machine_display_name", "agents", "open", "answered", "proposals"}
    # this machine's own screen still reads its company book: the boundary is only about what leaves
    own = machines.screen.get("/deck/operator/your-turn").json()
    assert {entry["item"]["book"] for entry in own["open"] if "machine" not in entry["item"]} == {"personal", "company"}
    assert {entry["item"]["book"] for entry in own["open"] if "machine" in entry["item"]} == {"personal"}
    assert "Inside" not in str([entry for entry in own["open"] if "machine" in entry["item"]])


def test_the_doors_give_nothing_to_a_caller_that_is_not_the_configured_machine_and_no_door_writes(machines):
    stranger = TestClient(machines.client.app, client=(OTHER_ADDRESS, 50000))
    for door in (DOOR_YOUR_TURN, DOOR_ITEMS):
        assert stranger.get(door).status_code == 403
        assert machines.client.get(door).status_code == 403
        assert machines.screen.get(door).status_code == 403
        assert machines.other.post(door, json={}).status_code == 405
        assert machines.other.patch(door, json={}).status_code == 405


def test_a_machine_off_the_tailnet_is_named_with_the_time_it_was_last_seen_and_no_row_of_it_is_shown(machines):
    ids = make_tree(machines)
    _ask(machines, "personal", "ses_deck", ids["task"], "Where?")
    machines.state["down"] = urllib.error.URLError("no route")
    machines.state["tailnet"] = {"online": False, "last_seen": "2026-12-20T03:12:00+00:00"}
    turn = machines.screen.get("/deck/operator/your-turn").json()
    assert [entry["item"].get("machine") for entry in turn["open"]] == [None]
    assert turn["peer_unreachable"] == ["company"]
    assert turn["peer_down"] == {"company": {"reason": "asleep", "last_seen": "2026-12-20T03:12:00+00:00"}}
    assert machines.screen.get("/deck/operator/items").json()["machines"] == []


def test_a_machine_on_the_tailnet_whose_backend_does_not_answer_is_told_apart_from_one_that_sleeps(machines):
    make_tree(machines)
    machines.state["down"] = urllib.error.URLError("refused")
    machines.state["tailnet"] = {"online": True, "last_seen": None}
    picture = machines.screen.get("/deck/operator/items").json()
    assert picture["peer_unreachable"] == ["company"] and picture["peer_down"] == {"company": {"reason": "backend_stopped", "last_seen": None}}
    assert [book["name"] for book in picture["books"]] == ["personal"] and picture["machines"] == []


def test_a_machine_the_watch_says_is_down_is_not_called_at_all(machines):
    make_tree(machines)
    machines.state["down"] = urllib.error.URLError("refused")
    machines.screen.get("/deck/operator/your-turn")
    assert machines.state["calls"] == [DOOR_YOUR_TURN]
    machines.state["down"] = None
    turn = machines.screen.get("/deck/operator/your-turn").json()
    assert machines.state["calls"] == [DOOR_YOUR_TURN] and turn["peer_unreachable"] == ["company"]
    peer_health_store.update("company", lambda previous: {**(previous or {}), "ok": True})
    assert machines.screen.get("/deck/operator/your-turn").json()["peer_unreachable"] == []
    assert machines.state["calls"] == [DOOR_YOUR_TURN, DOOR_YOUR_TURN]


def test_a_machine_that_answers_without_the_picture_is_named_as_not_giving_it(machines):
    machines.state["status"] = 404
    turn = machines.screen.get("/deck/operator/your-turn").json()
    assert turn["peer_unreachable"] == ["company"] and turn["peer_down"]["company"]["reason"] == "not_given"


def test_without_another_machine_the_answers_carry_no_machine_and_no_call_is_made(deck_env):
    make_tree(deck_env)
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    assert turn["peer_machines"] == [] and turn["peer_unreachable"] == [] and turn["peer_down"] == {}
    picture = deck_env.screen.get("/deck/operator/items").json()
    assert picture["machines"] == [] and picture["peer_machines"] == []


def test_a_machine_set_to_show_no_other_machine_asks_none_and_tells_its_screen_of_none_while_it_still_gives_its_own(machines):
    make_tree(machines)
    machines.guard.configure(deck_show_other_machines=False)
    machines.state["down"] = ConnectionRefusedError()
    turn = machines.screen.get("/deck/operator/your-turn").json()
    assert turn["peer_machines"] == [] and turn["peer_unreachable"] == [] and turn["peer_down"] == {}
    listed = machines.screen.get("/deck/operator/items").json()
    assert listed["machines"] == [] and listed["peer_machines"] == [] and listed["peer_down"] == {}
    assert machines.state["calls"] == []
    assert machines.other.get(peer_books.PEER_YOUR_TURN_PATH).status_code == 200, "the other machine still reads this one"

    machines.state["down"] = None
    for not_off in (True, None, "false", 0):   # only `false` turns it off
        machines.guard.configure(deck_show_other_machines=not_off)
        assert machines.screen.get("/deck/operator/your-turn").json()["peer_machines"] == ["company"]


def test_a_row_the_other_machine_gives_with_a_mark_of_its_own_or_a_broken_key_is_marked_by_this_machine_or_left_out(machines):
    key = [0, 1, 0, "2099", "personal"]
    body = {"ok": True, "open": [
        {"item": {"id": 1, "book": "personal", "machine": "elsewhere", "open_url": "http://evil"}, "path": [], "order_key": [*key, 1]},
        {"item": {"id": 2, "book": "personal"}, "path": [], "order_key": [0, "x", 0, "2099", "personal", 2]},
        {"item": {"id": 3, "book": "personal"}, "path": []},
        {"item": {"id": "4", "book": "personal"}, "path": [], "order_key": [*key, 4]},
        "junk"], "answered": [{"item": {"id": 5, "book": "personal", "updated_at": "b"}, "path": []},
                              {"item": {"id": 6, "book": "personal", "updated_at": "c"}, "path": []},
                              {"item": {"id": 7, "book": "personal", "updated_at": "a"}, "path": []}]}
    found = peer_books.PeerRead(names=["company"], answers={"company": body})
    own = {"open": [], "answered": [{"item": {"id": 8, "book": "personal", "updated_at": "d"}, "path": []}], "proposals": [], "count": 0}
    merged = peer_books.merge_your_turn(own, found)
    (kept,) = merged["open"]
    assert kept["item"]["machine"] == "company" and kept["item"]["open_url"] == f"{PEER_URL}/?deck=item&book=personal&id=1"
    assert [entry["item"]["id"] for entry in merged["answered"]] == [8, 6, 5, 7]


def _propose(env, book: str, tab: str, title: str, *, summary: str = "Put one task in") -> int:
    """A proposal of one provisional task in `book`, put forward by `tab` as `tabs deck` does. → the id of the bundle."""
    return env.client.post(f"/deck/proposals/{book}/rows", json={"tab": tab, "proposal": "p1", "summary": summary, "reason": "why", "context": "the talk", "since_last": "last", "now_state": "now", "if_passed": "then", "fields": {
        "level": "task", "parent_id": holding_project(env, tab, book), "title": title, "assignee": "me", "done_condition": "x",
        "start_planned": "2099-01-01", "due": "2099-12-01"}}).json()["proposal"]


def test_the_proposals_of_the_other_machine_are_read_here_each_marked_with_its_machine_and_the_page_of_its_conversation_there(machines):
    bundle = _propose(machines, "personal", "ses_deck", "Personal there")
    turn = machines.screen.get("/deck/operator/your-turn").json()
    own, theirs = turn["proposals"]
    assert "machine" not in own and own["book"] == "personal" and own["id"] == bundle
    assert theirs["machine"] == "company" and theirs["id"] == bundle and theirs["summary"] == "Put one task in"
    assert theirs["talk_url"] == f"{PEER_URL}/?deck=talk&book=personal&proposal={bundle}&summary=Put+one+task+in"
    assert all(entry["item"]["machine"] == "company" for entry in theirs["entries"])
    assert turn["count"] == 1, "the band counts this machine's own: the other machine's are decided there"


def test_a_proposal_of_a_book_inside_a_boundary_does_not_leave_the_machine_and_the_changes_are_not_given(machines):
    _propose(machines, "personal", "ses_deck", "Outside")
    _propose(machines, "company", "ses_company", "Inside company", summary="Secret company summary")
    given = machines.other.get(DOOR_YOUR_TURN).json()
    assert [bundle["book"] for bundle in given["proposals"]] == ["personal"]
    assert "Inside" not in str(given) and "Secret" not in str(given) and "changes" not in given
    own = machines.screen.get("/deck/operator/your-turn").json()
    assert sorted(bundle["book"] for bundle in own["proposals"] if "machine" not in bundle) == ["company", "personal"]
    assert "Secret" not in str([bundle for bundle in own["proposals"] if "machine" in bundle])


def test_a_proposal_the_other_machine_gives_broken_or_with_a_mark_of_its_own_is_marked_by_this_machine_or_left_out(machines):
    entry = {"item": {"id": 1, "book": "personal"}, "path": []}
    body = {"ok": True, "open": [], "answered": [], "proposals": [
        {"id": 3, "book": "personal", "created_at": "b", "machine": "elsewhere", "talk_url": "http://evil", "entries": [entry, {"item": {"book": "personal"}, "path": []}]},
        {"id": None, "book": "personal", "created_at": "a", "entries": [entry]},
        {"id": 4, "book": "personal", "entries": []},
        {"id": 5, "entries": [entry]}, "junk"]}
    merged = peer_books.merge_your_turn({"open": [], "answered": [], "proposals": [], "count": 0}, peer_books.PeerRead(names=["company"], answers={"company": body}))
    loose, kept = merged["proposals"]
    assert loose["id"] is None and "talk_url" not in loose and loose["machine"] == "company"
    assert kept["machine"] == "company" and kept["talk_url"] == f"{PEER_URL}/?deck=talk&book=personal&proposal=3" and len(kept["entries"]) == 1


def test_a_row_of_the_other_machine_carries_the_page_that_takes_to_its_conversation_there_with_its_title(machines):
    ids = make_tree(machines)
    asked = _ask(machines, "personal", "ses_deck", ids["task"], "Where?")
    theirs = machines.screen.get("/deck/operator/your-turn").json()["open"][1]["item"]
    assert theirs["talk_url"] == f"{PEER_URL}/?deck=talk&book=personal&id={asked}&title=Where%3F"
    (block,) = machines.screen.get("/deck/operator/items").json()["machines"]
    assert all(row["talk_url"].startswith(f"{PEER_URL}/?deck=talk&book=personal&id=") for row in block["books"][0]["items"])


def test_the_entries_the_other_machine_would_refuse_are_marked_here_as_one_of_our_own_and_the_bundle_is_not_in_the_count(machines):
    from backend.tests.deck.deck_env import made_before_the_rule

    bundle = _propose(machines, "personal", "ses_deck", "Legacy there")
    made_before_the_rule(machines, "Legacy there", "assignee")
    given = machines.other.get(DOOR_YOUR_TURN).json()["proposals"][0]
    assert given["blocked"] == 1 and given["entries"][0]["problems"] == ["missing_field:assignee"]
    turn = machines.screen.get("/deck/operator/your-turn").json()
    theirs = next(one for one in turn["proposals"] if one.get("machine") == "company")
    assert theirs["id"] == bundle and theirs["blocked"] == 1 and theirs["entries"][0]["problems"] == ["missing_field:assignee"]


def test_what_the_other_machine_says_of_its_entries_is_read_only_when_well_formed_and_a_machine_of_an_older_version_gives_no_mark(machines):
    entry = {"item": {"id": 1, "book": "personal"}, "path": []}
    body = {"ok": True, "open": [], "answered": [], "proposals": [
        {"id": 3, "book": "personal", "blocked": 99, "entries": [{**entry, "problems": ["parent_must_be:project"]}, {**entry, "problems": "junk"}, {**entry, "problems": [1]}, entry]},
        {"id": 4, "book": "personal", "blocked": 5, "entries": [entry]}]}
    merged = peer_books.merge_your_turn({"open": [], "answered": [], "proposals": [], "count": 0}, peer_books.PeerRead(names=["company"], answers={"company": body}))
    marked, older = merged["proposals"]
    assert marked["blocked"] == 1 and [entry.get("problems") for entry in marked["entries"]] == [["parent_must_be:project"], None, None, None]
    assert "blocked" not in older and "problems" not in older["entries"][0]
