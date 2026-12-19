"""Sending one message of Deck to the operator's device through the push the client already has (`backend/push/push.py`, whose keys
and subscriptions are the client's own), and the setting that switches it off. Used by `push_loop.py`.
"""
from __future__ import annotations

import backend._common.config as _config
from backend.deck.rules.push_message import PushMessage

CONFIG_KEY = "deck_push"


def is_enabled() -> bool:
    """Whether Deck's push is on: it is on unless the configuration says `false`."""
    return _config.get_config().get(CONFIG_KEY) is not False


async def send_deck_push(message: PushMessage) -> None:
    """Send the message to every subscribed device (loaded here, when first needed, since it reads the keys at its import)."""
    from backend.push.push import broadcast_push  # noqa: PLC0415

    await broadcast_push(message.body, title=message.title, url=message.url)
