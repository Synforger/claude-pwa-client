"""The fork made for the operator's words to a tab at work: named after the row the tab is working on, else after the words; made once for
a send however often it is repeated; left to the tab when the tab is at a break, is a fork or a child, has a voice conversation open, has
no conversation, a cold cache, or when the fork cannot be made. The wiring delivers the words to the fork and closes a fork it could
not deliver to."""
from __future__ import annotations

import asyncio
import time

import pytest

from backend._common.state import SessionDef
from backend.cache_warm.warm_settings import CACHE_LIFETIME_MINUTES
from backend.deck.doors import fork_door, fork_hands, talk_fork_door
from backend.routes import talk_fork_wiring
from backend.sleep.record_facts import RecordFacts
from backend.tests.deck.deck_env import AGENT, DECK_TIER, add_child_tab, deck_env, make_tree  # noqa: F401

WORDS = "Look at the calendar of next week"


class Forker:
    """The fork opener of a test: what it was asked and the forks it made (each a tab of the table)."""

    def __init__(self, env) -> None:
        self.env, self.calls = env, []

    async def open_fork(self, session_id: str, from_uuid, *, title=None) -> SessionDef:
        self.calls.append((session_id, from_uuid, title))
        fork = SessionDef(id=f"ses_talk{len(self.calls)}", agent_id=AGENT, title=title or "fork", created_at=0, parent_id=session_id, tier=DECK_TIER)
        self.env.tabs[fork.id] = fork
        return fork


@pytest.fixture
def at_work(deck_env, monkeypatch):
    """`ses_deck` is at work, with a conversation, a warm cache, no voice; the fork opener is a list."""
    forker = Forker(deck_env)
    monkeypatch.setattr(talk_fork_door, "open_fork", forker.open_fork)
    monkeypatch.setattr(talk_fork_door, "is_busy", lambda tab_id: True)
    monkeypatch.setattr(talk_fork_door, "is_voice_open", lambda tab_id: False)
    monkeypatch.setattr(talk_fork_door.jsonl_watcher, "get_jsonl_for", lambda tab_id: object())
    monkeypatch.setattr(fork_hands, "read_record", lambda meta: (None, RecordFacts(last_answer_at=time.time() - 60)))
    monkeypatch.setattr(fork_hands, "_conversation_of", lambda tab_id: "conversation-1")
    talk_fork_door._made.clear()
    return forker


def _talk(tab: str = "ses_deck", text: str = WORDS, key: str | None = None) -> str | None:
    return asyncio.run(talk_fork_door.fork_for_talk(tab, text, key))


def test_words_to_a_tab_at_work_go_to_a_fork_named_after_the_words_when_it_holds_no_row(deck_env, at_work):
    assert _talk() == "ses_talk1"
    assert at_work.calls == [("ses_deck", None, WORDS[:40])]


def test_the_fork_is_named_after_the_row_the_tab_took_up_and_has_not_finished(deck_env, at_work):
    ids = make_tree(deck_env)
    started = deck_env.client.post(f"/deck/items/personal/{ids['task']}/start", json={"tab": "ses_deck", "session_id": "conversation-1"})
    assert started.status_code == 200
    assert _talk() == "ses_talk1" and at_work.calls == [("ses_deck", None, "Task")]


def test_a_repeat_of_a_send_gets_the_fork_it_made_and_no_second(deck_env, at_work):
    assert _talk(key="send-1") == "ses_talk1" and _talk(key="send-1") == "ses_talk1"
    assert len(at_work.calls) == 1
    assert _talk(key="send-2") == "ses_talk2"


def test_a_tab_at_a_break_a_command_and_a_cold_cache_leave_the_words_to_the_tab(deck_env, at_work, monkeypatch):
    assert _talk(text="/compact") is None
    monkeypatch.setattr(fork_hands, "read_record",
                        lambda meta: (None, RecordFacts(last_answer_at=time.time() - (CACHE_LIFETIME_MINUTES + 1) * 60)))
    assert _talk() is None
    monkeypatch.setattr(talk_fork_door, "is_busy", lambda tab_id: False)
    assert _talk() is None
    assert at_work.calls == []


def test_a_fork_a_child_a_voice_conversation_and_a_tab_with_no_conversation_leave_the_words_to_the_tab(deck_env, at_work, monkeypatch):
    child = add_child_tab(deck_env)
    deck_env.tabs["ses_by_hand"] = SessionDef(id="ses_by_hand", agent_id=AGENT, title="fork", created_at=0, parent_id="ses_deck")
    assert _talk(child) is None and _talk("ses_by_hand") is None
    monkeypatch.setattr(talk_fork_door, "is_voice_open", lambda tab_id: True)
    assert _talk() is None
    monkeypatch.setattr(talk_fork_door, "is_voice_open", lambda tab_id: False)
    monkeypatch.setattr(talk_fork_door.jsonl_watcher, "get_jsonl_for", lambda tab_id: None)
    assert _talk() is None and at_work.calls == []


def test_a_tab_that_is_gone_and_a_fork_that_cannot_be_made_leave_the_words_to_the_tab(deck_env, at_work, monkeypatch):
    assert _talk("ses_nobody") is None

    async def failing(session_id, from_uuid, *, title=None):
        raise RuntimeError("no record to fork")

    monkeypatch.setattr(talk_fork_door, "open_fork", failing)
    assert _talk() is None


def test_the_wiring_delivers_the_words_to_the_fork_and_says_which_fork(deck_env, at_work, monkeypatch):
    delivered: list[tuple[str, str]] = []

    async def deliver(tab_id: str, text: str) -> dict:
        delivered.append((tab_id, text))
        return {"ok": True, "confirmed": True}

    monkeypatch.setattr(talk_fork_wiring, "deliver_or_keep", deliver)
    answer = asyncio.run(talk_fork_wiring.send_to_fork("ses_deck", WORDS, "send-1"))
    assert delivered == [("ses_talk1", WORDS)]
    assert answer["ok"] and answer["forked_to"] == "ses_talk1" and answer["forked_session"]["id"] == "ses_talk1"
    assert answer["forked_session"]["parent_id"] == "ses_deck"


def test_the_wiring_closes_a_fork_it_could_not_deliver_to_and_lets_the_error_through(deck_env, at_work, monkeypatch):
    closed: list[str] = []

    async def deliver(tab_id: str, text: str) -> dict:
        raise RuntimeError("not taken")

    async def close(tab_id: str) -> None:
        closed.append(tab_id)

    monkeypatch.setattr(talk_fork_wiring, "deliver_or_keep", deliver)
    monkeypatch.setattr(fork_door, "delete_session", close)
    with pytest.raises(RuntimeError):
        asyncio.run(talk_fork_wiring.send_to_fork("ses_deck", WORDS, None))
    assert closed == ["ses_talk1"]


def test_the_wiring_leaves_words_the_door_does_not_fork(deck_env, at_work, monkeypatch):
    monkeypatch.setattr(talk_fork_door, "is_busy", lambda tab_id: False)
    assert asyncio.run(talk_fork_wiring.send_to_fork("ses_deck", WORDS, None)) is None
