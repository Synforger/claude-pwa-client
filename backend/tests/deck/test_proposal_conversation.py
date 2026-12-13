"""The one door of "to the conversation" of a proposal: the tab that put it forward (a sleeping one is woken), and nothing else. A proposal whose tab is
gone has no conversation: the door refuses it (`deck_tab_gone`) and places no tab, makes no fork, hands the proposal to no one and tells no one. The JSON
of the proposals carries whether the tab is alive (`tab_alive`), and the operator takes a proposal whose tab is gone back with a door of their own."""
from __future__ import annotations

import pytest

from backend.deck.doors import tab_opener
from backend.tests.deck.deck_env import add_child_tab, deck_env, make_tree  # noqa: F401

TEXTS = {"reason": "the map is missing", "summary": "puts the map screen under the project", "context": "the operator: we need a map"}


@pytest.fixture
def woken(monkeypatch) -> list[str]:
    started: list[str] = []

    async def wake(tab_id: str) -> bool:
        started.append(tab_id)
        return False

    monkeypatch.setattr(tab_opener, "wake_tab", wake)
    return started


def _proposal(deck_env, tab: str = "ses_deck", name: str = "map") -> int:
    """A bundle `name` that `tab` puts forward (one row under the project). → its id."""
    ids = make_tree(deck_env)
    put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": tab, "proposal": name, **TEXTS, "fields": {
        "level": "task", "parent_id": ids["project"], "title": f"{name} screen", "assignee": "me", "owner": "me", "due": "2099-12-10", "done_condition": "it works"}})
    assert put.status_code == 200, put.text
    return put.json()["proposal"]


def _open(deck_env, proposal: int, book: str = "personal"):
    return deck_env.screen.post(f"/deck/operator/proposals/{book}/{proposal}/conversation")


def _withdraw(deck_env, proposal: int, book: str = "personal"):
    return deck_env.screen.post(f"/deck/operator/proposals/{book}/{proposal}/withdraw")


def _shown(deck_env) -> list[dict]:
    return deck_env.screen.get("/deck/operator/your-turn").json()["proposals"]


def _gone_proposal(deck_env) -> int:
    """A bundle that a child tab put forward and that tab was closed afterwards."""
    child = add_child_tab(deck_env)
    proposal = _proposal(deck_env, child, "gone")
    del deck_env.tabs[child]
    return proposal


def test_a_proposal_whose_tab_is_there_opens_that_tab(deck_env, woken):
    proposal = _proposal(deck_env)
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_deck" and "taken_over" not in answer.json()
    assert woken == ["ses_deck"] and deck_env.typed == []


def test_a_proposal_whose_tab_sleeps_is_opened_too(deck_env, woken, monkeypatch):
    proposal = _proposal(deck_env)
    monkeypatch.setattr(tab_opener, "tab_needs_wake", lambda tab_id: True)
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["was"] == "asleep" and woken == ["ses_deck"]


def test_a_proposal_whose_tab_is_gone_is_refused_and_no_tab_is_placed_forked_or_told(deck_env, woken):
    proposal = _gone_proposal(deck_env)
    tabs_before = set(deck_env.tabs)
    answer = _open(deck_env, proposal)
    assert answer.status_code == 404 and answer.json()["detail"]["code"] == "deck_tab_gone"
    assert set(deck_env.tabs) == tabs_before and woken == [] and deck_env.typed == []
    assert [(bundle["id"], bundle["tab"]) for bundle in _shown(deck_env)] == [(proposal, "ses_child")]


def test_a_proposal_that_is_not_there_is_told_so_and_the_door_is_closed_to_the_tabs(deck_env, woken):
    assert _open(deck_env, 9999).json()["detail"]["code"] == "deck_not_found"
    assert deck_env.public.post("/deck/operator/proposals/personal/1/conversation").status_code == 403


def test_the_json_says_whether_the_tab_of_a_proposal_is_alive(deck_env):
    alive = _proposal(deck_env)
    gone = _gone_proposal(deck_env)
    by_id = {bundle["id"]: bundle for bundle in _shown(deck_env)}
    assert by_id[alive]["tab_alive"] is True and by_id[gone]["tab_alive"] is False


def test_the_provisional_rows_of_no_proposal_are_not_alive_either(deck_env):
    ids = make_tree(deck_env)
    made = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Loose", "assignee": "me", "owner": "me", "due": "2099-12-10", "done_condition": "it works", "state": "provisional"}})
    assert made.status_code == 200, made.text
    loose = [bundle for bundle in _shown(deck_env) if bundle["id"] is None]
    assert [bundle["tab_alive"] for bundle in loose] == [False]


def test_the_operator_takes_a_proposal_whose_tab_is_gone_back_as_the_operator(deck_env):
    proposal = _gone_proposal(deck_env)
    taken = _withdraw(deck_env, proposal)
    assert taken.status_code == 200 and taken.json() == {"ok": True, "taken": 1}
    assert _shown(deck_env) == []
    rows = deck_env.screen.get("/deck/operator/items", params={"book": "personal"}).json()["books"][0]["items"]
    assert [row["state"] for row in rows if row["title"] == "gone screen"] == ["cancelled"]
    record = deck_env.client.get(f"/deck/items/personal/{[row['id'] for row in rows if row['title'] == 'gone screen'][0]}/record", params={"tab": "ses_deck"})
    assert record.status_code == 200 and record.json()["events"][-1]["writer_id"] == "operator"


def test_a_proposal_that_is_not_there_cannot_be_taken_back_and_the_door_is_closed_to_the_tabs(deck_env):
    assert _withdraw(deck_env, 9999).json()["detail"]["code"] == "deck_not_found"
    assert deck_env.public.post("/deck/operator/proposals/personal/1/withdraw").status_code == 403
