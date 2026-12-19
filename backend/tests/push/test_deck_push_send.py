"""Deck's push goes through the push the client already has: the message's title and body are what `broadcast_push` is given, its open path (`url`), and no tab
(a push for the operator's device, not for a conversation)."""
from __future__ import annotations

import asyncio

import pytest

import backend.push.push as push_mod
from backend.deck.doors import push_sender
from backend.deck.rules.push_message import PushMessage


def test_the_message_is_sent_with_the_push_the_client_has_and_names_no_tab(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple] = []

    async def fake_broadcast(message: str, title: str | None = None, session_id: str | None = None, *, url: str | None = None) -> None:
        calls.append((message, title, session_id, url))

    monkeypatch.setattr(push_mod, "broadcast_push", fake_broadcast)
    asyncio.run(push_sender.send_deck_push(PushMessage("Deck", "あなたの番 1 件: Which colour?", "/?deck=item&book=personal&id=7")))
    assert calls == [("あなたの番 1 件: Which colour?", "Deck", None, "/?deck=item&book=personal&id=7")]
