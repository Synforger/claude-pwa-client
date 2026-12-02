"""The streaming response of an ask that says when it is over (`CallerWatchingResponse`). Used by `routes/ask.py`.

Starlette hears the client's disconnect while a streaming response is sent, stops sending, and returns from the response's
`__call__` without an error. The turn the ask typed goes on in the tab, and nothing inside the sent iterator can stop it:
the cancellation of the disconnect is renewed at each `await` of a cleanup there, so an Escape and the wait for it never
run. What does run is the code after `await super().__call__(...)`, which only has to say the response is over.
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Callable

from starlette.responses import StreamingResponse
from starlette.types import Receive, Scope, Send


class CallerWatchingResponse(StreamingResponse):
    """A streaming response that calls `on_over` once it is over: everything sent, or the caller gone. `on_over` is a
    plain call that only says so (= `ask_turn.AskStream.caller_left`); the ask's own wait then stops the turn when it
    is still running, in a task of its own that this response's cancellation does not reach."""

    def __init__(self, content: AsyncIterator[str], on_over: Callable[[], None], *, media_type: str) -> None:
        super().__init__(content, media_type=media_type)
        self._on_over = on_over

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._on_over()
