"""What is left of the forks Deck made before it stopped making them, and the door that opens the tab of a row. A tab that asks the operator a question keeps
the question whatever else it has on hand: no fork is made, `forked_to` is not answered and nobody is told. A fork made earlier stays the tab of its row, is shown in the
operator's list, is put to sleep by the patrol, and is closed a week after its row was closed or when the row is gone."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from backend._common.state import SessionDef
from backend.deck.doors import fork_patrol, tab_opener
from backend.deck.rules.fork_keeping import FORK_KEEP_DAYS
from backend.routes import tab_waking
from backend.tests.deck.deck_env import AGENT, DECK_TIER, add_child_tab, ask_decision, deck_env, make_tree, wait_for  # noqa: F401

ASK = {"title": "Which database should hold the rows of the calendar?", "due": "2099-12-01", "recommendation": "sqlite",
       "candidates": ["sqlite", "postgres"], "done_condition": "decided"}


def _ask(deck_env, **changes) -> dict:
    return ask_decision(deck_env, {**ASK, **changes}).json()


def _old_fork(deck_env, row: int, tab_id: str = "ses_fork1") -> None:
    """A fork made before Deck stopped making them: a tab under `ses_deck` that holds the row."""
    deck_env.tabs[tab_id] = SessionDef(id=tab_id, agent_id=AGENT, title="Which database?", created_at=0, parent_id="ses_deck", tier=DECK_TIER,
                                       deck_fork=f"personal:{row}")
    moved = deck_env.client.patch(f"/deck/items/personal/{row}", json={"tab": "ses_deck", "changes": {"counterpart_tab": tab_id}})
    assert moved.status_code == 200, moved.text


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
    assert _tabs(deck_env) == before and not any(meta.deck_fork for meta in deck_env.tabs.values()) and deck_env.typed == []


def test_a_row_given_to_the_operator_by_a_write_is_kept_by_the_tab_the_same_way(deck_env):
    ids = make_tree(deck_env)
    made = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "subtask", "parent_id": ids["task"], "title": "Later a question", "assignee": "me", "done_condition": "decided",
        "start_planned": "2099-12-01", "due": "2099-12-01"}}).json()
    changed = deck_env.client.patch(f"/deck/items/personal/{made['item']['id']}", json={"tab": "ses_deck", "changes": {
        "assignee": "operator", "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"]}}).json()
    assert "forked_to" not in made and "forked_to" not in changed and changed["item"]["counterpart_tab"] == "ses_deck"
    assert not any(meta.deck_fork for meta in deck_env.tabs.values()) and deck_env.typed == []


def test_the_list_shows_the_fork_that_holds_a_row_and_the_answer_goes_to_it(deck_env):
    make_tree(deck_env)
    row = _ask(deck_env, title="Second question?")["item"]["id"]
    _old_fork(deck_env, row)
    listed = deck_env.screen.get("/deck/operator/items").json()["books"]
    forks = next(book["forks"] for book in listed if book["name"] == "personal")
    assert forks == {str(row): {"tab": "ses_fork1", "title": "Which database?"}}
    deck_env.typed.clear()
    answered = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": row, "recommend": True})
    assert answered.status_code == 200 and answered.json()["told"] == ["ses_fork1"]
    assert wait_for(lambda: deck_env.typed) and deck_env.typed[0][0] == "ses_fork1" and 'kind="answered"' in deck_env.typed[0][1]


def test_the_patrol_sleeps_a_fork_until_its_row_has_been_closed_for_a_week_and_then_closes_it(deck_env, monkeypatch):
    make_tree(deck_env)
    _ask(deck_env, title="First question?")
    _old_fork(deck_env, _ask(deck_env, title="Second question?")["item"]["id"])
    closed, slept = [], []

    async def close(tab_id: str) -> None:
        closed.append(tab_id)

    async def sleep(tab_id: str, minutes: int) -> bool:
        slept.append((tab_id, minutes))
        return True

    monkeypatch.setattr(fork_patrol, "delete_session", close)
    monkeypatch.setattr(fork_patrol, "put_to_sleep", sleep)
    monkeypatch.setattr(fork_patrol, "is_busy", lambda tab_id: False)
    assert asyncio.run(fork_patrol.look_after_forks()) == 1
    assert slept == [("ses_fork1", fork_patrol.FORK_QUIET_MINUTES)] and closed == []
    row = int(deck_env.tabs["ses_fork1"].deck_fork.split(":")[1])
    deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": row, "recommend": True})
    slept.clear()
    assert asyncio.run(fork_patrol.look_after_forks()) == 1 and slept == [("ses_fork1", fork_patrol.FORK_QUIET_MINUTES)] and closed == []
    in_six_days = datetime.now(timezone.utc) + timedelta(days=FORK_KEEP_DAYS) - timedelta(hours=1)
    monkeypatch.setattr(fork_patrol, "_now", lambda: in_six_days)
    assert asyncio.run(fork_patrol.look_after_forks()) == 1 and closed == []
    in_seven_days = datetime.now(timezone.utc) + timedelta(days=FORK_KEEP_DAYS, hours=1)
    monkeypatch.setattr(fork_patrol, "_now", lambda: in_seven_days)
    monkeypatch.setattr(fork_patrol, "is_busy", lambda tab_id: True)
    assert asyncio.run(fork_patrol.look_after_forks()) == 0 and closed == []
    monkeypatch.setattr(fork_patrol, "is_busy", lambda tab_id: False)
    assert asyncio.run(fork_patrol.look_after_forks()) == 1 and closed == ["ses_fork1"]


def test_the_patrol_closes_the_fork_of_a_row_that_is_gone_from_its_book(deck_env, monkeypatch):
    deck_env.tabs["ses_gone"] = SessionDef(id="ses_gone", agent_id=AGENT, title="fork-gone", created_at=0, parent_id="ses_deck",
                                           deck_fork="personal:999")
    make_tree(deck_env)
    closed: list[str] = []

    async def close(tab_id: str) -> None:
        closed.append(tab_id)

    monkeypatch.setattr(fork_patrol, "delete_session", close)
    monkeypatch.setattr(fork_patrol, "is_busy", lambda tab_id: False)
    assert asyncio.run(fork_patrol.look_after_forks()) == 1 and closed == ["ses_gone"]


def test_a_fork_the_operator_made_is_never_looked_after_by_deck(deck_env, monkeypatch):
    deck_env.tabs["ses_by_hand"] = SessionDef(id="ses_by_hand", agent_id=AGENT, title="fork", created_at=0, parent_id="ses_deck")

    async def never(*args, **kwargs):
        raise AssertionError("a tab of the operator's was touched")

    monkeypatch.setattr(fork_patrol, "put_to_sleep", never)
    monkeypatch.setattr(fork_patrol, "delete_session", never)
    assert asyncio.run(fork_patrol.look_after_forks()) == 0


def test_opening_the_tab_of_a_row_answers_at_once_and_starts_a_sleeping_tab_in_the_background_and_leaves_a_running_one(deck_env, monkeypatch):
    release = asyncio.Event()
    woken: list[str] = []

    async def wake(tab_id: str) -> bool:
        woken.append(tab_id)
        await release.wait()
        return True

    monkeypatch.setattr(tab_opener, "wake_tab", wake)
    monkeypatch.setattr(tab_opener, "tab_needs_wake", lambda tab_id: tab_id == "ses_fork1")
    deck_env.tabs["ses_fork1"] = SessionDef(id="ses_fork1", agent_id=AGENT, title="the fork", created_at=0, parent_id="ses_deck",
                                            deck_fork="personal:9", sleep=object())
    asleep = deck_env.screen.post("/deck/operator/tabs/ses_fork1/open").json()
    # the answer came while the wake was still going on: the tab is `waking` until it ends
    assert asleep == {"ok": True, "tab": "ses_fork1", "title": "the fork", "was": "asleep", "opened": True, "fork": True}
    assert tab_waking.state_of("ses_fork1") == tab_waking.WAKING
    running = deck_env.screen.post("/deck/operator/tabs/ses_deck/open").json()
    assert running == {"ok": True, "tab": "ses_deck", "title": "deck", "was": "running", "opened": False, "fork": False}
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
