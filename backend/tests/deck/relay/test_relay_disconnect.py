"""A screen that closes while a read of several books is being answered is gone, not an error: the door ends quietly."""
from __future__ import annotations

import asyncio
import logging

import pytest

from backend.tests.deck.deck_env import TAILNET_CLIENT, deck_env  # noqa: F401
from backend.tests.deck.relay.two_machines import machines  # noqa: F401


def _closed_before_the_body_was_read(app, path: str) -> list[dict]:
    """Call `GET path` from the operator's screen with a connection that is already closed. → what the app sent."""
    sent: list[dict] = []

    async def receive() -> dict:
        return {"type": "http.disconnect"}

    async def send(message: dict) -> None:
        sent.append(message)

    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http", "path": path,
             "raw_path": path.encode(), "root_path": "", "query_string": b"", "headers": [(b"host", b"127.0.0.1")],
             "client": TAILNET_CLIENT, "server": ("127.0.0.1", 8765)}
    asyncio.run(app(scope, receive, send))
    return sent


@pytest.mark.parametrize("path", ["/deck/operator/items", "/deck/operator/your-turn", "/deck/operator/outlook"])
def test_a_screen_that_closed_leaves_no_error_behind(machines, caplog, path):
    with caplog.at_level(logging.INFO):
        _closed_before_the_body_was_read(machines.client.app, path)
    assert [record for record in caplog.records if record.levelno >= logging.ERROR or record.exc_info] == []
    assert any(record.levelno == logging.INFO and "closed" in record.getMessage() and path in record.getMessage() for record in caplog.records)
