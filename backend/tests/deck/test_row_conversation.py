"""The one door of "to the conversation" of a question of the operator's: a row whose own tab is gone or that has none goes to the tab of the
tier that holds the row (placed when it was closed), which takes the row over and is told; a row whose tab is at work goes to a fork of that
tab's conversation, which holds the row from then on and is told; any other row goes to its own tab, opened as the door of a tab opens it.
A row nobody holds is refused with a code of its own, and a row that is not there is told so."""
from __future__ import annotations

from types import SimpleNamespace

import time

import pytest

from backend._common.state import SessionDef
from backend.deck.doors import fork_door, fork_hands, row_conversation, tab_opener
from backend.sleep.record_facts import RecordFacts
from backend.tests.deck.deck_env import AGENT, DECK_TIER, DECK_TIER_ID, add_child_tab, deck_env, make_tree, wait_for  # noqa: F401


@pytest.fixture
def woken(monkeypatch) -> list[str]:
    started: list[str] = []

    async def wake(tab_id: str) -> bool:
        started.append(tab_id)
        return False

    monkeypatch.setattr(tab_opener, "wake_tab", wake)
    return started


def _question(deck_env, *, tier_id: str = DECK_TIER_ID, counterpart: str | None = "ses_gone") -> int:
    """A question of the operator's under a task held by `tier_id`, with `counterpart` as its tab."""
    ids = make_tree(deck_env)
    changed = deck_env.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": "ses_deck", "changes": {"assignee": tier_id}})
    assert changed.status_code == 200, changed.text
    fields = {"level": "subtask", "parent_id": ids["task"], "title": "Which one?", "assignee": "operator", "due": "2099-12-01",
              "recommendation": "a", "candidates": ["a", "b"], "done_condition": "decided"}
    if counterpart is not None:
        fields["counterpart_tab"] = counterpart
    made = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": fields})
    assert made.status_code == 200, made.text
    return made.json()["item"]["id"]


def _open(deck_env, row: int):
    return deck_env.screen.post(f"/deck/operator/items/personal/{row}/conversation")


def _counterpart(deck_env, row: int) -> str | None:
    rows = deck_env.screen.get("/deck/operator/items").json()["books"]
    return next(item["counterpart_tab"] for book in rows if book["name"] == "personal" for item in book["items"] if item["id"] == row)


def test_a_question_whose_tab_is_gone_goes_to_the_tab_of_the_tier_that_holds_its_task_and_that_tab_is_told(deck_env, woken):
    row = _question(deck_env)
    answer = _open(deck_env, row)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_deck" and answer.json()["taken_over"] is True
    assert _counterpart(deck_env, row) == "ses_deck" and woken == ["ses_deck"]
    assert wait_for(lambda: deck_env.typed) and deck_env.typed[0][0] == "ses_deck"
    assert 'kind="asking"' in deck_env.typed[0][1] and f'item="{row}"' in deck_env.typed[0][1]


def test_a_question_made_with_no_tab_goes_the_same_way(deck_env, woken):
    row = _question(deck_env, counterpart=None)
    answer = _open(deck_env, row)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_deck" and _counterpart(deck_env, row) == "ses_deck"


def test_a_question_whose_tab_is_there_opens_that_tab_and_takes_nothing_over(deck_env, woken):
    row = _question(deck_env, counterpart="ses_client")
    answer = _open(deck_env, row)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_client" and answer.json()["taken_over"] is False
    assert _counterpart(deck_env, row) == "ses_client" and deck_env.typed == []


def test_a_tier_whose_tab_was_closed_gets_its_tab_placed_as_tabs_open_places_it(deck_env, woken, monkeypatch):
    row = _question(deck_env)
    del deck_env.tabs["ses_deck"]
    placed: list[tuple[str, str]] = []

    def place(agent_id: str, tier: str) -> SessionDef:
        placed.append((agent_id, tier))
        meta = SessionDef(id="ses_placed", agent_id=agent_id, title="placed", created_at=0, tier=tier, tier_tab=tier)
        deck_env.tabs[meta.id] = meta
        return meta

    monkeypatch.setattr(row_conversation, "place_tab", place)
    monkeypatch.setattr(row_conversation, "tier_agents", lambda: {AGENT: {"cwd": "/agent"}})
    monkeypatch.setattr(row_conversation, "folder_tiers", lambda folder: ["normal", DECK_TIER])
    answer = _open(deck_env, row)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_placed" and placed == [(AGENT, DECK_TIER)]
    assert _counterpart(deck_env, row) == "ses_placed"


def test_a_question_nobody_holds_is_refused_with_its_own_code(deck_env, woken, monkeypatch):
    row = _question(deck_env)
    del deck_env.tabs["ses_deck"]
    monkeypatch.setattr(row_conversation, "tier_agents", lambda: {})
    refused = _open(deck_env, row)
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "deck_no_conversation"


def test_a_row_that_is_not_there_is_told_so_and_the_door_is_closed_to_the_tabs(deck_env, woken):
    assert _open(deck_env, 9999).json()["detail"]["code"] == "deck_row_gone"
    assert deck_env.public.post("/deck/operator/items/personal/1/conversation").status_code == 403


def test_a_tab_that_is_gone_is_not_what_the_screen_is_sent_to(deck_env, woken):
    row = _question(deck_env)
    assert _open(deck_env, row).json()["tab"] != "ses_gone"


class _Forks:
    """The fork opener of a test: what it was asked, and the forks it made (each a tab of the table)."""

    def __init__(self, env) -> None:
        self.env, self.calls = env, []

    async def open_fork(self, session_id: str, from_uuid, *, title=None) -> SessionDef:
        self.calls.append((session_id, from_uuid, title))
        fork = SessionDef(id=f"ses_visit{len(self.calls)}", agent_id=AGENT, title=title or "fork", created_at=0, parent_id=session_id, tier=DECK_TIER)
        self.env.tabs[fork.id] = fork
        return fork


@pytest.fixture
def at_work(deck_env, monkeypatch) -> _Forks:
    """The tab `ses_client` is at work, with a conversation whose cache is warm; forks are made by a list."""
    forks = _Forks(deck_env)
    monkeypatch.setattr(fork_door, "open_fork", forks.open_fork)
    monkeypatch.setattr(fork_door, "save_sessions_meta", lambda: None)
    monkeypatch.setattr(fork_door, "is_busy", lambda tab_id: tab_id == "ses_client")
    monkeypatch.setattr(fork_door.jsonl_watcher, "get_jsonl_for", lambda tab_id: object())
    monkeypatch.setattr(fork_hands, "read_record", lambda meta: (None, RecordFacts(last_answer_at=time.time() - 60)))
    return forks


def test_a_question_whose_tab_is_at_work_goes_to_a_fork_that_holds_the_row_from_then_on_and_is_told(deck_env, woken, at_work):
    row = _question(deck_env, counterpart="ses_client")
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_visit1" and answer["forked"] is True and answer["taken_over"] is False and answer["fork"] is True
    assert answer["forked_session"]["id"] == "ses_visit1" and answer["forked_session"]["deck_fork"] == f"personal:{row}"
    assert at_work.calls == [("ses_client", None, "Task › Which one?")]
    assert _counterpart(deck_env, row) == "ses_visit1"
    assert wait_for(lambda: deck_env.typed) and deck_env.typed[0][0] == "ses_visit1" and 'kind="forked"' in deck_env.typed[0][1]


def test_pressing_again_moves_to_the_fork_and_makes_no_second(deck_env, woken, at_work):
    row = _question(deck_env, counterpart="ses_client")
    _open(deck_env, row)
    again = _open(deck_env, row).json()
    assert again["tab"] == "ses_visit1" and again["forked"] is False and len(at_work.calls) == 1


def test_a_question_whose_tab_is_at_a_break_goes_to_the_tab_itself(deck_env, woken, at_work, monkeypatch):
    monkeypatch.setattr(fork_door, "is_busy", lambda tab_id: False)
    row = _question(deck_env, counterpart="ses_client")
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_client" and answer["forked"] is False and at_work.calls == []


def test_a_tab_at_work_whose_cache_has_run_out_is_moved_to_and_not_forked(deck_env, woken, at_work, monkeypatch):
    monkeypatch.setattr(fork_hands, "read_record", lambda meta: (None, RecordFacts(last_answer_at=time.time() - 2 * 24 * 3600)))
    row = _question(deck_env, counterpart="ses_client")
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_client" and answer["forked"] is False and at_work.calls == []


def test_a_tab_with_no_conversation_a_child_and_a_fork_are_never_forked(deck_env, woken, at_work, monkeypatch):
    child = add_child_tab(deck_env, parent="ses_client")
    deck_env.tabs["ses_by_hand"] = SessionDef(id="ses_by_hand", agent_id=AGENT, title="fork", created_at=0, parent_id="ses_client")
    monkeypatch.setattr(fork_door, "is_busy", lambda tab_id: True)
    for tab in (child, "ses_by_hand"):
        row = _question(deck_env, counterpart=tab)
        assert _open(deck_env, row).json()["tab"] == tab
    monkeypatch.setattr(fork_door.jsonl_watcher, "get_jsonl_for", lambda tab_id: None)
    row = _question(deck_env, counterpart="ses_client")
    assert _open(deck_env, row).json()["tab"] == "ses_client" and at_work.calls == []


def test_a_fork_that_cannot_be_made_sends_the_operator_to_the_tab_itself(deck_env, woken, at_work, monkeypatch):
    async def failing(session_id, from_uuid, *, title=None):
        raise RuntimeError("no record to fork")

    monkeypatch.setattr(fork_door, "open_fork", failing)
    row = _question(deck_env, counterpart="ses_client")
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_client" and answer["forked"] is False and _counterpart(deck_env, row) == "ses_client"


def test_an_answered_row_whose_tab_is_gone_is_not_handed_over_and_is_told_the_tab_is_gone(deck_env, woken):
    row = _question(deck_env)
    answered = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": row, "recommend": True})
    assert answered.status_code == 200
    deck_env.typed.clear()
    gone = _open(deck_env, row)
    assert gone.status_code == 404 and gone.json()["detail"]["code"] == "deck_tab_gone"
    assert _counterpart(deck_env, row) == "ses_gone" and woken == [] and deck_env.typed == []
