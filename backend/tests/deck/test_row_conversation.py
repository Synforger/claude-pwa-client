"""The one door of "to the conversation" of a question of the operator's: the operator is always sent to a fork that holds that question only, made
now of the conversation of the row's tab (or of the tab of the tier that holds the row, placed when it was closed, when the row's own tab is gone), whether the
tab is at work, at a break or has stood still for days; the fork's first message says what the question is. A tab with no conversation to cut a fork from is
moved to as it is (a tier tab that takes the row over is told). The door answers as soon as the tab is decided, and the claude starts in the background.
A row nobody holds is refused with a code of its own, and a row that is not there is told so."""
from __future__ import annotations

import sqlite3
from types import SimpleNamespace

import asyncio

import pytest

from backend._common.state import SessionDef
from backend.deck.doors import fork_door, row_conversation, tab_opener, tier_holder
from backend.routes import tab_waking
from backend.tests.deck.deck_env import AGENT, DECK_TIER, DECK_TIER_ID, add_child_tab, deck_env, make_tree, wait_for  # noqa: F401
from backend.tests.deck.test_proposal_conversation import PLACE_TIER, agent_tree, put_tab_in_tier, record_placing, stand_book_in


@pytest.fixture
def woken(monkeypatch) -> list[str]:
    started: list[str] = []

    async def wake(tab_id: str) -> bool:
        started.append(tab_id)
        return False

    monkeypatch.setattr(tab_opener, "wake_tab", wake)
    monkeypatch.setattr(fork_door, "wake_tab", wake)
    monkeypatch.setattr(tab_opener, "tab_needs_wake", lambda tab_id: True)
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


def _open(deck_env, row: int, book: str = "personal"):
    return deck_env.screen.post(f"/deck/operator/items/{book}/{row}/conversation")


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

    monkeypatch.setattr(tier_holder, "place_tab", place)
    monkeypatch.setattr(tier_holder, "tier_agents", lambda: {AGENT: {"cwd": "/agent"}})
    monkeypatch.setattr(tier_holder, "folder_tiers", lambda folder: ["normal", DECK_TIER])
    answer = _open(deck_env, row)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_placed" and placed == [(AGENT, DECK_TIER)]
    assert _counterpart(deck_env, row) == "ses_placed"


def test_a_question_nobody_holds_is_refused_with_its_own_code(deck_env, woken, monkeypatch):
    row = _question(deck_env)
    del deck_env.tabs["ses_deck"]
    monkeypatch.setattr(tier_holder, "tier_agents", lambda: {})
    refused = _open(deck_env, row)
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "deck_no_conversation"


def test_a_question_whose_tier_the_folder_lost_goes_to_the_tier_above_and_then_to_the_normal_tab_of_an_agent_of_the_book(deck_env, woken, monkeypatch):
    row = _question(deck_env, tier_id=f"{AGENT}:{DECK_TIER}/tiers/Gone")
    answer = _open(deck_env, row)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_deck" and answer.json()["taken_over"] is True
    other = _question(deck_env, tier_id="agent_elsewhere:tiers/X")
    del deck_env.tabs["ses_deck"]
    placed: list[tuple[str, str]] = []

    def place(agent_id: str, tier: str) -> SessionDef:
        placed.append((agent_id, tier))
        meta = SessionDef(id="ses_placed", agent_id=agent_id, title="placed", created_at=0, tier=tier, tier_tab=tier)
        deck_env.tabs[meta.id] = meta
        return meta

    monkeypatch.setattr(tier_holder, "place_tab", place)
    monkeypatch.setattr(tier_holder, "tier_agents", lambda: {AGENT: {"cwd": "/agent"}})
    monkeypatch.setattr(tier_holder, "folder_tiers", lambda folder: ["normal"])
    answered = _open(deck_env, other)
    assert answered.status_code == 200 and answered.json()["tab"] == "ses_placed" and placed == [(AGENT, "normal")]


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

    async def open_fork(self, session_id: str, from_uuid, *, title=None, start=True) -> SessionDef:
        self.calls.append((session_id, from_uuid, title, start))
        fork = SessionDef(id=f"ses_visit{len(self.calls)}", agent_id=AGENT, title=title or "fork", created_at=0, parent_id=session_id, tier=DECK_TIER)
        self.env.tabs[fork.id] = fork
        return fork


@pytest.fixture
def forks(deck_env, monkeypatch) -> _Forks:
    """The tabs have a conversation to cut a fork from; forks are made by a list."""
    made = _Forks(deck_env)
    monkeypatch.setattr(fork_door, "open_fork", made.open_fork)
    monkeypatch.setattr(fork_door, "save_sessions_meta", lambda: None)
    monkeypatch.setattr(fork_door.jsonl_watcher, "get_jsonl_for", lambda tab_id: object())
    return made


@pytest.mark.parametrize("busy", [True, False])
def test_a_question_goes_to_a_fork_that_holds_the_row_from_then_on_and_says_the_question_first(deck_env, woken, forks, monkeypatch, busy):
    monkeypatch.setattr("backend.routes.overview.is_busy", lambda tab_id: busy)
    row = _question(deck_env, counterpart="ses_client")
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_visit1" and answer["forked"] is True and answer["taken_over"] is False and answer["fork"] is True
    assert answer["forked_session"]["id"] == "ses_visit1" and answer["forked_session"]["deck_fork"] == f"personal:{row}"
    # the claude of the fork starts in the background: it was not started by the fork opener
    assert forks.calls == [("ses_client", None, "Task › Which one?", False)]
    assert _counterpart(deck_env, row) == "ses_visit1"
    assert wait_for(lambda: deck_env.typed) and deck_env.typed[0][0] == "ses_visit1"
    first = deck_env.typed[0][1]
    assert 'kind="forked"' in first and "問い: Which one?" in first and "推奨: a" in first and "候補: a / b" in first
    assert "期限: due 2099-12-01" in first and "訊いたのは: " in first and "ses_visit1" not in first


def test_a_tab_that_stood_still_for_days_is_forked_all_the_same(deck_env, woken, forks, monkeypatch):
    monkeypatch.setattr("backend.routes.overview.is_busy", lambda tab_id: False)
    row = _question(deck_env, counterpart="ses_client")
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_visit1" and answer["forked"] is True and len(forks.calls) == 1


def test_a_question_whose_tab_is_gone_goes_to_a_fork_of_the_tab_of_the_tier_that_holds_it(deck_env, woken, forks):
    row = _question(deck_env)
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_visit1" and answer["forked"] is True and answer["taken_over"] is True
    assert forks.calls[0][0] == "ses_deck" and _counterpart(deck_env, row) == "ses_visit1"
    assert wait_for(lambda: deck_env.typed) and deck_env.typed[0][0] == "ses_visit1" and 'kind="forked"' in deck_env.typed[0][1]


def test_pressing_again_moves_to_the_fork_and_makes_no_second(deck_env, woken, forks):
    row = _question(deck_env, counterpart="ses_client")
    _open(deck_env, row)
    again = _open(deck_env, row).json()
    assert again["tab"] == "ses_visit1" and again["forked"] is False and len(forks.calls) == 1


def test_the_door_answers_before_the_claude_of_the_fork_is_started(deck_env, forks, monkeypatch):
    release = asyncio.Event()
    started: list[str] = []

    async def slow_wake(tab_id: str) -> bool:
        started.append(tab_id)
        await release.wait()
        return True

    monkeypatch.setattr(fork_door, "wake_tab", slow_wake)
    row = _question(deck_env, counterpart="ses_client")
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_visit1" and tab_waking.state_of("ses_visit1") == tab_waking.WAKING
    assert wait_for(lambda: started == ["ses_visit1"])


def test_a_tab_with_no_conversation_is_moved_to_as_it_is(deck_env, woken, forks, monkeypatch):
    monkeypatch.setattr(fork_door.jsonl_watcher, "get_jsonl_for", lambda tab_id: None)
    row = _question(deck_env, counterpart="ses_client")
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_client" and answer["forked"] is False and forks.calls == [] and _counterpart(deck_env, row) == "ses_client"


def test_a_fork_that_cannot_be_made_sends_the_operator_to_the_tab_itself(deck_env, woken, forks, monkeypatch):
    async def failing(session_id, from_uuid, *, title=None, start=True):
        raise RuntimeError("no record to fork")

    monkeypatch.setattr(fork_door, "open_fork", failing)
    row = _question(deck_env, counterpart="ses_client")
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_client" and answer["forked"] is False and _counterpart(deck_env, row) == "ses_client"


def test_an_answered_row_whose_tab_is_there_opens_that_tab_and_makes_no_fork(deck_env, woken, forks):
    row = _question(deck_env, counterpart="ses_client")
    answered = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": row, "recommend": True})
    assert answered.status_code == 200
    answer = _open(deck_env, row).json()
    assert answer["tab"] == "ses_client" and answer["forked"] is False and forks.calls == []


def test_an_answered_row_whose_tab_is_gone_is_not_handed_over_and_is_told_the_tab_is_gone(deck_env, woken):
    row = _question(deck_env)
    answered = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": row, "recommend": True})
    assert answered.status_code == 200
    deck_env.typed.clear()
    gone = _open(deck_env, row)
    assert gone.status_code == 404 and gone.json()["detail"]["code"] == "deck_tab_gone"
    assert _counterpart(deck_env, row) == "ses_gone" and woken == [] and deck_env.typed == []


# A book with a boundary stands in a folder of the agent's tree: when no tier the row names is here, the tier of that folder holds it.

def test_a_question_of_a_book_with_a_boundary_goes_to_the_tab_of_the_tier_that_holds_its_place_when_the_tiers_it_names_are_not_here(deck_env, woken, monkeypatch):
    tree = agent_tree(deck_env, monkeypatch)
    stand_book_in(deck_env, tree / PLACE_TIER)
    row = _question(deck_env, tier_id="agent_elsewhere:tiers/Company/tiers/Sales")
    del deck_env.tabs["ses_deck"]
    put_tab_in_tier(deck_env, "ses_company_head", "tiers/Company")
    put_tab_in_tier(deck_env, "ses_sales", PLACE_TIER)
    answer = _open(deck_env, row, "hub")
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_sales" and answer.json()["taken_over"] is True
    assert _counterpart(deck_env, row) == "ses_sales"


def _disown(deck_env) -> None:
    """Make the owner and assignee of every row a name that is no tier's."""
    with sqlite3.connect(deck_env.root / "state" / "personal.sqlite") as connection:
        connection.execute("UPDATE items SET owner = 'me' WHERE owner LIKE '%:%'")
        connection.execute("UPDATE items SET assignee = 'me' WHERE assignee LIKE '%:%'")


def test_a_question_that_names_no_tier_goes_the_same_way_and_places_the_tab_when_it_has_none(deck_env, woken, monkeypatch):
    tree = agent_tree(deck_env, monkeypatch)
    stand_book_in(deck_env, tree / PLACE_TIER)
    row = _question(deck_env, tier_id="me")
    _disown(deck_env)
    del deck_env.tabs["ses_deck"]
    placed = record_placing(deck_env, monkeypatch)
    answer = _open(deck_env, row, "hub")
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_placed" and placed == [(AGENT, PLACE_TIER)]


def test_a_question_of_a_book_whose_place_is_in_no_tier_goes_to_the_normal_tab_as_before(deck_env, woken, monkeypatch):
    agent_tree(deck_env, monkeypatch)
    row = _question(deck_env, tier_id="agent_elsewhere:tiers/Company/tiers/Sales")
    del deck_env.tabs["ses_deck"]
    placed = record_placing(deck_env, monkeypatch)
    answer = _open(deck_env, row)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_placed" and placed == [(AGENT, "normal")]
