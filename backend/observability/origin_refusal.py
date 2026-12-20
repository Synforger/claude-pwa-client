"""Answer a request the origin table refuses. Used by `request_origin.py`, before the app has seen the request."""
from __future__ import annotations

import json

from starlette.types import Scope, Send

REFUSED_CODE = "request_origin_refused"
REFUSED_MESSAGE = "この送り元からの要求は受け付けません"
REFUSED_STATUS = 403
# The close code of a policy violation. Sent before the accept, the server answers the handshake with 403.
REFUSED_CLOSE_CODE = 1008


async def send_refusal(scope: Scope, send: Send) -> None:
    """Refuse the request of `scope` without reading it."""
    if scope["type"] == "websocket":
        await send({"type": "websocket.close", "code": REFUSED_CLOSE_CODE})
        return
    body = json.dumps({"detail": {"code": REFUSED_CODE, "message": REFUSED_MESSAGE}}, ensure_ascii=False).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    await send({"type": "http.response.start", "status": REFUSED_STATUS, "headers": headers})
    await send({"type": "http.response.body", "body": body})
