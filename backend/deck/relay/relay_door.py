"""Run a door of this backend in this process, for a call the other machine carried here, and give back what the door answered.

The call goes to the app's router with an ASGI scope of its own: the request is the one the tab or the screen made on the other machine, from this machine's own address, and the
caller (`RelayedCaller`) is on the scope for the door to find (`relayed_caller.py`). The middlewares of the app are not passed again (the call was judged where it came in).
A refusal of the door (`HTTPException`, a body the door's model does not take) is answered as the app answers it. Used by `relay_take.py`.
"""
from __future__ import annotations

import json
from contextlib import AsyncExitStack
from typing import Any
from urllib.parse import urlencode

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import HTTPException, RequestValidationError
from starlette.types import Message

from backend.deck.relay.relay_send import WRAPPED_VALUE
from backend.deck.relay.relayed_caller import RELAYED_CALLER_KEY, RelayedCaller

#: The address a carried call is run from (this machine: the doors of the tabs answer this machine only).
LOCAL_ADDRESS = ("127.0.0.1", 0)
#: The key of the ASGI scope FastAPI reads the stack that closes what a door opened from.
EXIT_STACK_KEY = "fastapi_middleware_astack"


def _scope(app: FastAPI, method: str, path: str, query: dict[str, str], caller: RelayedCaller) -> dict[str, Any]:
    return {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "http", "path": path, "raw_path": path.encode(),
            "root_path": "", "query_string": urlencode(query).encode(), "headers": [(b"content-type", b"application/json"), (b"host", b"127.0.0.1")],
            "client": LOCAL_ADDRESS, "server": LOCAL_ADDRESS, "app": app, RELAYED_CALLER_KEY: caller}


def _wrapped(value: Any) -> dict[str, Any]:
    """The answer as an object: a door that answers a list is wrapped, since the call between the machines carries objects."""
    return value if isinstance(value, dict) else {WRAPPED_VALUE: value}


async def run_door(app: FastAPI, method: str, path: str, query: dict[str, str], body: Any, caller: RelayedCaller) -> tuple[int, dict[str, Any]]:
    """The status and the body the door of `method path` answers for `caller`."""
    sent = {"status": 500, "chunks": []}
    raw = json.dumps(body).encode() if body is not None else b""
    pending = [{"type": "http.request", "body": raw, "more_body": False}]

    async def receive() -> Message:
        return pending.pop() if pending else {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        if message["type"] == "http.response.start":
            sent["status"] = message["status"]
        elif message["type"] == "http.response.body":
            sent["chunks"].append(message.get("body", b""))

    scope = _scope(app, method, path, query, caller)
    try:
        # FastAPI's own middleware holds the stack that closes what a door opens (files of an upload); the router, called without it, needs one on the scope
        async with AsyncExitStack() as stack:
            scope[EXIT_STACK_KEY] = stack
            await app.router(scope, receive, send)
    except HTTPException as error:
        return error.status_code, {"detail": error.detail}
    except RequestValidationError as error:
        return 422, {"detail": jsonable_encoder(error.errors())}
    text = b"".join(sent["chunks"])
    return sent["status"], _wrapped(json.loads(text) if text.strip() else {})
