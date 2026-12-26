"""The one place a door gives a call up to the machine that keeps the book it names.

A door chooses its book by name where it reads the path or the body (`routes/deck.py` `_book`, `routes/deck_operator.py` `_written_book`); for a name that the declarations say is kept on
the other machine (`RemoteBook`) it raises `RelayRequired` there. A router made with `RelayRoute` catches it around the door and carries the call (`relay_send.py`) in the door's place:
the answer is the other machine's door's, as it was given (what it would write in a folder is done here: `folder_ops.py`). A tab's call carries the tab (`Caller`) and the operator's words it rests on, read here from the tab's own record
(`said_words.py`), and its words are judged for the place of the book first; the operator's call from the screen carries the operator.

A door made with `RelayRoute` also ends quietly when its caller closed before the request was read (a screen that was shut while a read was being answered): nobody
is left to answer, and it is no error of the backend.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Coroutine

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from starlette.requests import ClientDisconnect

from backend._common import config as _config
from backend.deck.book_declaration import RemoteBook
from backend.deck.doors.caller import Caller
from backend.deck.relay.folder_ops import ANSWER_KEY, replay
from backend.deck.relay.relay_call import READ_METHODS, call_of
from backend.deck.relay.relay_judge import judge_write
from backend.deck.relay.relay_send import carry
from backend.deck.relay.said_words import checked_words

logger = logging.getLogger(__name__)

#: The status of a request whose caller closed before it was answered (no one reads it; the access log shows it)
CLIENT_CLOSED_STATUS = 499


class RelayRequired(Exception):
    """The door was called for a book the other machine keeps (`remote`), by the tab `caller` (None: the operator at the screen)."""

    def __init__(self, remote: RemoteBook, caller: Caller | None = None) -> None:
        super().__init__(remote.name)
        self.remote = remote
        self.caller = caller


async def _relayed(route: APIRoute, request: Request, needed: RelayRequired) -> Response:
    call = await call_of(request, route, needed.remote.name)
    words = None
    if needed.caller is None:
        caller: dict[str, Any] = {"tab": None, "tier": None, "machine": _config.MACHINE_NAME}
    else:
        caller = {"tab": needed.caller.tab_id, "tier": needed.caller.tier_id, "machine": _config.MACHINE_NAME}
        if isinstance(call.body, dict):
            words = await checked_words(needed.caller.tab_id, call.body.get("operator_said"), call.body.get("operator_quote"))
        if call.method not in READ_METHODS:
            await judge_write(needed.remote, call.body, words)
    answer = await carry(needed.remote, call, caller, words)
    body = answer.body
    if isinstance(body, dict) and ANSWER_KEY in body:
        # what the door would write in a folder is done here, in the folders of the machine of the tab (the row's `work_path` and its record were written by the keeper)
        refused = await asyncio.to_thread(replay, body.get(ANSWER_KEY))
        body = {**{name: value for name, value in body.items() if name != ANSWER_KEY}, **({"folder_error": refused} if refused else {})}
    return JSONResponse(body, status_code=answer.status)


class RelayRoute(APIRoute):
    """A route that carries the call to the other machine when its door says the book is kept there (`RelayRequired`)."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        door = super().get_route_handler()

        async def handler(request: Request) -> Response:
            try:
                try:
                    return await door(request)
                except RelayRequired as needed:
                    return await _relayed(self, request, needed)
            except ClientDisconnect:
                logger.info("deck: the caller closed before its request was read: %s %s", request.method, request.url.path)
                return Response(status_code=CLIENT_CLOSED_STATUS)

        return handler
