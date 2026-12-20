"""The door that opens the tab of a row, and the question a tab asks: a tab that asks the operator a question keeps the question whatever else it has on hand,
no fork is made, `forked_to` is not answered and nobody is told."""
from __future__ import annotations

import asyncio

from backend._common.state import SessionDef
from backend.deck.doors import tab_opener
from backend.routes import tab_waking
from backend.tests.deck.deck_env import AGENT, DECK_TIER, add_child_tab, ask_decision, deck_env, make_tree, wait_for  # noqa: F401

ASK = {"title": "Which database should hold the rows of the calendar?", "due": "2099-12-01", "recommendation": "sqlite",
       "candidates": ["sqlite", "postgres"], "done_condition": "decided"}


def _ask(deck_env, **changes) -> dict:
    return ask_decision(deck_env, {**ASK, **changes}).json()


def _tabs(deck_env) -> set[str]:
    return set(deck_env.tabs)


def test_a_tab_that_asks_keeps_its_question_whatever_it_has_on_hand_and_no_fork_is_made(deck_env, monkeypatch):
    make_tree(deck_env)
    child = add_child_tab(deck_env)
    monkeypatch.setattr("backend.routes.overview.is_busy", lambda tab_id: tab_id == child)
    before = _tabs(deck_env)
    first = _ask(deck_env, title="First question?")
    second = _ask(deck_env, title="Second question?")
    for asked in (first, second):
        assert "forked_to" not in asked and asked["item"]["counterpart_tab"] == "ses_deck"
    assert _tabs(deck_env) == before and deck_env.typed == []


def test_a_row_given_to_the_operator_by_a_write_is_kept_by_the_tab_the_same_way(deck_env):
    ids = make_tree(deck_env)
    made = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "subtask", "parent_id": ids["task"], "title": "Later a question", "assignee": "me", "done_condition": "decided",
        "start_planned": "2099-12-01", "due": "2099-12-01"}}).json()
    changed = deck_env.client.patch(f"/deck/items/personal/{made['item']['id']}", json={"tab": "ses_deck", "changes": {
        "assignee": "operator", "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"]}}).json()
    assert "forked_to" not in made and "forked_to" not in changed and changed["item"]["counterpart_tab"] == "ses_deck"
    assert deck_env.typed == []


def test_opening_the_tab_of_a_row_answers_at_once_and_starts_a_sleeping_tab_in_the_background_and_leaves_a_running_one(deck_env, monkeypatch):
    release = asyncio.Event()
    woken: list[str] = []

    async def wake(tab_id: str) -> bool:
        woken.append(tab_id)
        await release.wait()
        return True

    monkeypatch.setattr(tab_opener, "wake_tab", wake)
    monkeypatch.setattr(tab_opener, "tab_needs_wake", lambda tab_id: tab_id == "ses_fork1")
    deck_env.tabs["ses_fork1"] = SessionDef(id="ses_fork1", agent_id=AGENT, title="the sleeper", created_at=0, parent_id="ses_deck",
                                            sleep=object())
    asleep = deck_env.screen.post("/deck/operator/tabs/ses_fork1/open").json()
    # the answer came while the wake was still going on: the tab is `waking` until it ends
    assert asleep == {"ok": True, "tab": "ses_fork1", "title": "the sleeper", "was": "asleep", "opened": True}
    assert tab_waking.state_of("ses_fork1") == tab_waking.WAKING
    running = deck_env.screen.post("/deck/operator/tabs/ses_deck/open").json()
    assert running == {"ok": True, "tab": "ses_deck", "title": "deck", "was": "running", "opened": False}
    assert wait_for(lambda: woken == ["ses_fork1"]) and tab_waking.state_of("ses_deck") is None


def test_a_wake_that_fails_leaves_the_tab_failed_and_the_next_press_tries_again(deck_env, monkeypatch):
    tries: list[str] = []

    async def wake(tab_id: str) -> bool:
        tries.append(tab_id)
        raise RuntimeError("did not start")

    monkeypatch.setattr(tab_opener, "wake_tab", wake)
    monkeypatch.setattr(tab_opener, "tab_needs_wake", lambda tab_id: True)
    assert deck_env.screen.post("/deck/operator/tabs/ses_deck/open").status_code == 200
    assert wait_for(lambda: tab_waking.state_of("ses_deck") == tab_waking.FAILED)
    assert deck_env.screen.post("/deck/operator/tabs/ses_deck/open").status_code == 200
    assert wait_for(lambda: len(tries) == 2)


def test_opening_a_tab_that_is_gone_is_refused_and_the_door_is_closed_to_the_tabs(deck_env):
    gone = deck_env.screen.post("/deck/operator/tabs/ses_closed/open")
    assert gone.status_code == 404 and gone.json()["detail"]["code"] == "deck_tab_gone"
    assert deck_env.public.post("/deck/operator/tabs/ses_deck/open").status_code == 403
