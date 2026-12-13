"""The one place a door that takes the operator's words asks whether they go to another tab than the one they were sent to (a fork
of it, `routes/talk_fork_wiring.py`). The terminal is below the layer that can make a fork, so the maker is handed in at the start
(`wire`) and the doors only ask `redirected`. Without a maker nothing is redirected. Used by `terminal/routes.py`.
"""
from __future__ import annotations

from typing import Awaitable, Callable

# (tab the words were sent to, the words as they will be typed, the screen's id of the send) -> the answer of the send to the other
# tab (carrying `forked_to`), or None when the words go to the tab they were sent to.
Redirect = Callable[[str, str, str | None], Awaitable[dict | None]]

_redirect: Redirect | None = None


def wire(redirect: Redirect | None) -> None:
    """Give the doors what decides, makes the fork and sends (None takes it away again)."""
    global _redirect
    _redirect = redirect


async def redirected(tab_id: str, text: str, send_key: str | None) -> dict | None:
    """The answer of sending `text` to the tab it is redirected to, None when it is not redirected."""
    return None if _redirect is None else await _redirect(tab_id, text, send_key)
