"""The fork of a tab's conversation for a question of the operator's: made only when the tab has something else on hand, held by
the fork as the row's counterpart tab and told in one message, left with the tab when no fork can be made, answered to the fork,
shown in the list, looked after by the patrol (put to sleep, and closed a week after its row was closed or when the row is gone), and the door that opens
the tab of a row."""
from __future__ import annotations

import asyncio
import time
from datetime import datetime, timedelta, timezone

from backend._common.state import SessionDef
from backend.sleep.record_facts import RecordFacts
from backend.cache_warm.warm_settings import CACHE_LIFETIME_MINUTES
from backend.deck.doors import fork_door, fork_hands, fork_patrol, tab_opener
from backend.deck.rules.fork_keeping import FORK_KEEP_DAYS
from backend.deck.rules.fork_title import PART_CHARS
from backend.routes import tab_waking
from backend.tests.deck.deck_env import AGENT, DECK_TIER, add_child_tab, deck_env, make_tree, wait_for  # noqa: F401

ASK = {"title": "Which database should hold the rows of the calendar?", "due": "2099-12-01", "recommendation": "sqlite",
       "candidates": ["sqlite", "postgres"], "done_condition": "decided"}


_QUIET_MINUTES = [1]


class Forks:
    """The fork opener of a test: what it was asked and the forks it made (each a tab of the table)."""

    def __init__(self, env) -> None:
        self.env, self.calls = env, []

    async def open_fork(self, session_id: str, from_uuid, *, title=None, start=True) -> SessionDef:
        self.calls.append((session_id, from_uuid, title))
        fork = SessionDef(id=f"ses_fork{len(self.calls)}", agent_id=AGENT, title=title or "fork", created_at=0, parent_id=session_id,
                          tier=DECK_TIER)
        self.env.tabs[fork.id] = fork
        return fork


def _forks(deck_env, monkeypatch) -> Forks:
    forks = Forks(deck_env)
    monkeypatch.setattr(fork_door, "open_fork", forks.open_fork)
    monkeypatch.setattr(fork_door, "save_sessions_meta", lambda: None)
    monkeypatch.setattr(fork_hands, "_conversation_of", lambda tab_id: "conversation-1")
    monkeypatch.setattr(fork_hands, "is_busy", lambda tab_id: False)
    monkeypatch.setattr(fork_hands, "read_record", lambda meta: (None, RecordFacts(last_answer_at=time.time() - _QUIET_MINUTES[0] * 60)))
    _QUIET_MINUTES[0] = 1
    return forks


def _ask(deck_env, **changes) -> dict:
    return deck_env.client.post("/deck/decisions", json={"tab": "ses_deck", "book": "personal", "fields": {**ASK, **changes}}).json()


def test_a_tab_with_nothing_else_on_hand_keeps_its_question_and_waits(deck_env, monkeypatch):
    forks = _forks(deck_env, monkeypatch)
    make_tree(deck_env)
    asked = _ask(deck_env)
    assert asked["forked_to"] is None and asked["item"]["counterpart_tab"] == "ses_deck"
    assert forks.calls == [] and deck_env.typed == []


def test_a_tab_with_a_child_at_work_gets_a_fork_that_holds_the_row_and_is_told(deck_env, monkeypatch):
    forks = _forks(deck_env, monkeypatch)
    make_tree(deck_env)
    child = add_child_tab(deck_env)
    monkeypatch.setattr(fork_hands, "is_busy", lambda tab_id: tab_id == child)
    asked = _ask(deck_env)
    fork_id = asked["forked_to"]
    assert fork_id == "ses_fork1" and asked["item"]["counterpart_tab"] == fork_id
    assert forks.calls == [("ses_deck", None, ASK["title"][:PART_CHARS])]
    assert deck_env.tabs[fork_id].deck_fork == f"personal:{asked['item']['id']}"
    assert wait_for(lambda: deck_env.typed) and deck_env.typed[0][0] == fork_id
    assert 'kind="forked"' in deck_env.typed[0][1] and f'item="{asked["item"]["id"]}"' in deck_env.typed[0][1]


def test_a_child_that_is_not_working_is_no_reason_to_fork(deck_env, monkeypatch):
    forks = _forks(deck_env, monkeypatch)
    make_tree(deck_env)
    add_child_tab(deck_env)
    assert _ask(deck_env)["forked_to"] is None and forks.calls == []


def test_a_row_the_conversation_took_up_and_has_not_finished_is_another_errand(deck_env, monkeypatch):
    forks = _forks(deck_env, monkeypatch)
    ids = make_tree(deck_env)
    started = deck_env.client.post(f"/deck/items/personal/{ids['task']}/start", json={"tab": "ses_deck", "session_id": "conversation-1"})
    assert started.status_code == 200
    assert _ask(deck_env)["forked_to"] == "ses_fork1" and len(forks.calls) == 1


def test_a_second_question_is_another_talk_with_the_operator_and_goes_to_a_fork(deck_env, monkeypatch):
    forks = _forks(deck_env, monkeypatch)
    make_tree(deck_env)
    first = _ask(deck_env, title="First question?")
    second = _ask(deck_env, title="Second question?")
    assert first["forked_to"] is None and first["item"]["counterpart_tab"] == "ses_deck"
    assert second["forked_to"] == "ses_fork1" and second["item"]["counterpart_tab"] == "ses_fork1"
    assert len(forks.calls) == 1


def test_a_fork_that_cannot_be_made_leaves_the_question_with_the_tab(deck_env, monkeypatch):
    _forks(deck_env, monkeypatch)
    make_tree(deck_env)

    async def failing(session_id, from_uuid, *, title=None):
        raise RuntimeError("no record to fork")

    monkeypatch.setattr(fork_door, "open_fork", failing)
    _ask(deck_env, title="First question?")
    second = _ask(deck_env, title="Second question?")
    assert second["forked_to"] is None and second["item"]["counterpart_tab"] == "ses_deck" and deck_env.typed == []


def test_a_row_given_to_the_operator_by_a_change_is_forked_the_same_way(deck_env, monkeypatch):
    forks = _forks(deck_env, monkeypatch)
    ids = make_tree(deck_env)
    _ask(deck_env, title="First question?")
    made = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "subtask", "parent_id": ids["task"], "title": "Later a question", "assignee": "me", "done_condition": "decided",
        "due": "2099-12-01"}}).json()
    assert made["forked_to"] is None and forks.calls == []
    changed = deck_env.client.patch(f"/deck/items/personal/{made['item']['id']}", json={"tab": "ses_deck", "changes": {
        "assignee": "operator", "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"]}}).json()
    assert changed["forked_to"] == "ses_fork1" and changed["item"]["counterpart_tab"] == "ses_fork1"


def test_the_operators_answer_goes_to_the_fork_and_the_list_shows_the_fork_of_the_row(deck_env, monkeypatch):
    _forks(deck_env, monkeypatch)
    make_tree(deck_env)
    _ask(deck_env, title="First question?")
    held = _ask(deck_env, title="Second question?")
    row = held["item"]["id"]
    deck_env.tabs["ses_fork1"].sleep = object()
    listed = deck_env.screen.get("/deck/operator/items").json()["books"]
    forks = next(book["forks"] for book in listed if book["name"] == "personal")
    assert forks == {str(row): {"tab": "ses_fork1", "title": "Second question?", "asleep": True}}
    wait_for(lambda: deck_env.typed)
    deck_env.typed.clear()
    answered = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": row, "recommend": True})
    assert answered.status_code == 200 and answered.json()["told"] == ["ses_fork1"]
    assert wait_for(lambda: deck_env.typed) and deck_env.typed[0][0] == "ses_fork1" and 'kind="answered"' in deck_env.typed[0][1]


def test_the_patrol_sleeps_a_fork_until_its_row_has_been_closed_for_a_week_and_then_closes_it(deck_env, monkeypatch):
    _forks(deck_env, monkeypatch)
    make_tree(deck_env)
    _ask(deck_env, title="First question?")
    _ask(deck_env, title="Second question?")
    closed, slept = [], []

    async def close(tab_id: str) -> None:
        closed.append(tab_id)

    async def sleep(tab_id: str, minutes: int) -> bool:
        slept.append((tab_id, minutes))
        return True

    monkeypatch.setattr(fork_door, "delete_session", close)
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
    _forks(deck_env, monkeypatch)
    deck_env.tabs["ses_gone"] = SessionDef(id="ses_gone", agent_id=AGENT, title="fork-gone", created_at=0, parent_id="ses_deck",
                                           deck_fork="personal:999")
    make_tree(deck_env)
    closed: list[str] = []

    async def close(tab_id: str) -> None:
        closed.append(tab_id)

    monkeypatch.setattr(fork_door, "delete_session", close)
    monkeypatch.setattr(fork_patrol, "is_busy", lambda tab_id: False)
    assert asyncio.run(fork_patrol.look_after_forks()) == 1 and closed == ["ses_gone"]


def test_a_fork_the_operator_made_is_never_looked_after_by_deck(deck_env, monkeypatch):
    deck_env.tabs["ses_by_hand"] = SessionDef(id="ses_by_hand", agent_id=AGENT, title="fork", created_at=0, parent_id="ses_deck")

    async def never(*args, **kwargs):
        raise AssertionError("a tab of the operator's was touched")

    monkeypatch.setattr(fork_patrol, "put_to_sleep", never)
    monkeypatch.setattr(fork_door, "delete_session", never)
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


def test_a_tab_quiet_for_longer_than_the_cache_lives_keeps_its_question_and_is_not_forked(deck_env, monkeypatch):
    forks = _forks(deck_env, monkeypatch)
    make_tree(deck_env)
    child = add_child_tab(deck_env)
    monkeypatch.setattr(fork_hands, "is_busy", lambda tab_id: tab_id == child)
    _QUIET_MINUTES[0] = CACHE_LIFETIME_MINUTES + 1
    cold = _ask(deck_env)
    assert cold["forked_to"] is None and cold["item"]["counterpart_tab"] == "ses_deck" and forks.calls == []
    _QUIET_MINUTES[0] = CACHE_LIFETIME_MINUTES - 1
    warm = _ask(deck_env, title="Another question?")
    assert warm["forked_to"] == "ses_fork1"


def test_a_question_under_a_task_names_its_fork_after_that_task_and_the_question(deck_env, monkeypatch):
    forks = _forks(deck_env, monkeypatch)
    ids = make_tree(deck_env)
    child = add_child_tab(deck_env)
    monkeypatch.setattr(fork_hands, "is_busy", lambda tab_id: tab_id == child)
    made = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "subtask", "parent_id": ids["task"], "title": "Later a question", "assignee": "me", "done_condition": "decided",
        "due": "2099-12-01"}}).json()
    deck_env.client.patch(f"/deck/items/personal/{made['item']['id']}", json={"tab": "ses_deck", "changes": {
        "assignee": "operator", "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"]}})
    assert forks.calls[-1][2] == "Task › Later a question"


def test_a_tab_that_is_in_its_own_turn_when_it_asks_is_not_forked_for_that_alone(deck_env, monkeypatch):
    """The tab that asks runs `tabs deck ask` inside a turn, so it always counts as at work when the question is made: that is no
    "something else on hand". Only the operator coming to a tab that works on is told apart (`row_conversation`)."""
    forks = _forks(deck_env, monkeypatch)
    make_tree(deck_env)
    monkeypatch.setattr(fork_hands, "is_busy", lambda tab_id: True)
    assert _ask(deck_env)["forked_to"] is None and forks.calls == []
