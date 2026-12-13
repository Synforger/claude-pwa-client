"""The way of a question of the operator's to a conversation when its own tab is gone or it has none: the tab of the tier that holds the row
(placed when it was closed) takes the row over and is told; the row's own tab is opened as the door of a tab opens it; a row nobody holds
is refused with a code of its own, and a row that is not there is told so."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from backend._common.state import SessionDef
from backend.deck.doors import row_conversation, tab_opener
from backend.tests.deck.deck_env import AGENT, DECK_TIER, DECK_TIER_ID, deck_env, make_tree, wait_for  # noqa: F401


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
