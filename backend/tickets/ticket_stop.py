"""What a door of the tickets answers when the backend is asked to stop while the door waits (`_internal/stop_signal.py`).

uvicorn gives the responses 3 seconds at a stop. A door that reads a ticket waits for the guard's command and for the other
machine, which takes longer, so it was cut at that time: a traceback in the log and a bare 500 for `tabs`. The waits now end at the
stop (`guard_command.py`, `ticket_relay.py`, `ticket_held.py`) and `StopAnsweringRoute` answers the reader `ticket_backend_stopping`
(503; `params.reason` is `backend_stopping`): nothing was changed, so the same command is sent again once the backend is back.
Used by `routes/tickets.py`.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import HTTPException, Request, Response
from fastapi.routing import APIRoute

from backend._internal.stop_signal import BackendStopping

logger = logging.getLogger(__name__)

#: `params.reason` of every answer to a stop (= as the delivery of a message says it, `routes/agent_messages.py`)
STOPPING_REASON = "backend_stopping"
READ_CODE = "ticket_backend_stopping"
READ_MESSAGE = ("backend が止まる所です。 票は読めていません (= 読むだけなので、 何も変わっていません)。 "
                "backend が起動し直してから、 同じ命令をもう一度打ってください")


def refusal_by_stop() -> HTTPException:
    """The answer to a stop for a door that reads."""
    logger.info("ticket door: the backend is stopping; a read answered %s", READ_CODE)
    return HTTPException(503, detail={"code": READ_CODE, "message": READ_MESSAGE, "params": {"reason": STOPPING_REASON}})


class StopAnsweringRoute(APIRoute):
    """A route whose door answers a stop of the backend in the ticket's words (see the head of this file)."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def answering(request: Request) -> Response:
            try:
                return await handler(request)
            except BackendStopping:
                raise refusal_by_stop() from None

        return answering
