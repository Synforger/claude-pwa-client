"""Record a request that reaches a door of the operator's without a credential. Nothing is refused.

Which doors are the operator's comes from the ledger of the contracts (the `caller` field of
`contracts/schema/http-endpoints.yaml` and `ws-channels.yaml`), read here through the generated tables. A request to one
of them that carries no `Authorization` header leaves one line, at most one per door and User-Agent in ten minutes; the
header's value is not read. The line holds the template of the route, never the real path.

Used by `backend/main.py`, which installs it on the main app and on the page app.
"""
from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend._common.local_door import LOCAL_CLIENTS, is_tailnet_address
from backend._generated.http_endpoints import CALLER_BY_DOOR as HTTP_CALLER_BY_DOOR
from backend._generated.ws_channels import CALLER_BY_DOOR as WS_CALLER_BY_DOOR
from backend.observability.request_origin import method_label, route_label

logger = logging.getLogger(__name__)

OPERATOR = "operator"
# The same door and User-Agent leave one line in this time.
REPEAT_SEC = 600
# How many door and User-Agent pairs are remembered; the one logged longest ago is forgotten past this.
MAX_REMEMBERED_COUNT = 1000
# How much of the User-Agent is logged.
MAX_USER_AGENT_LENGTH = 80

_PARAMETER_RE = re.compile(r"\{[^}]*\}")


def door_key(app_name: str, method: str, template: str) -> tuple[str, str, str]:
    """A door without the names of its path parameters, so the ledger's `{sid}` meets the route's `{session_id}`."""
    return app_name, method, _PARAMETER_RE.sub("{}", template)


CALLER_BY_KEY = {
    door_key(*door): caller for door, caller in {**HTTP_CALLER_BY_DOOR, **WS_CALLER_BY_DOOR}.items()
}


class OperatorDoorMiddleware:
    """Pure ASGI middleware: forwards everything unchanged, and logs a request to an operator's door without a
    credential once the router has chosen the route (at the first send, or at the end when nothing was sent).
    """

    def __init__(self, app: ASGIApp, *, app_name: str, clock: Callable[[], float] = time.monotonic) -> None:
        self.app = app
        self._app_name = app_name
        self._clock = clock
        self._logged_at: dict[tuple[str, str, str], float] = {}
        self._is_failure_logged = False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket") or _header(scope, b"authorization") is not None:
            await self.app(scope, receive, send)
            return

        is_recorded = False

        async def send_recording(message: Message) -> None:
            nonlocal is_recorded
            if not is_recorded:
                is_recorded = True
                self._record(scope)
            await send(message)

        try:
            await self.app(scope, receive, send_recording)
        finally:
            if not is_recorded:
                self._record(scope)

    def _record(self, scope: Scope) -> None:
        try:
            method, template = method_label(scope), route_label(scope)
            if CALLER_BY_KEY.get(door_key(self._app_name, method, template)) != OPERATOR:
                return
            user_agent = _user_agent_label(_header(scope, b"user-agent"))
            if not self._is_due((method, template, user_agent)):
                return
            logger.info("operator door without credential: method=%s path=%s ua=%s from=%s",
                        method, template, user_agent, _source_label(scope))
        except Exception as error:  # the record must never fail a request; it is logged once instead
            if not self._is_failure_logged:
                self._is_failure_logged = True
                logger.warning("operator door record failed, requests go on unchanged", exc_info=error)

    def _is_due(self, key: tuple[str, str, str]) -> bool:
        now = self._clock()
        logged_at = self._logged_at.get(key)
        if logged_at is not None and now - logged_at < REPEAT_SEC:
            return False
        # Put back at the end, so the first key is always the one logged longest ago.
        self._logged_at.pop(key, None)
        if len(self._logged_at) >= MAX_REMEMBERED_COUNT:
            del self._logged_at[next(iter(self._logged_at))]
        self._logged_at[key] = now
        return True


def _header(scope: Scope, wanted: bytes) -> bytes | None:
    return next((value for name, value in scope.get("headers") or () if name == wanted), None)


def _user_agent_label(raw: bytes | None) -> str:
    if raw is None:
        return "(none)"
    text = raw[:MAX_USER_AGENT_LENGTH].decode("latin-1")
    return "".join(character if character.isprintable() else "?" for character in text)


def _source_label(scope: Scope) -> str:
    client = scope.get("client")
    host = client[0] if client else None
    if host in LOCAL_CLIENTS:
        return "loopback"
    return "tailnet" if is_tailnet_address(host) else "other"


def install(app: Any, *, app_name: str) -> None:
    """Register the middleware on a FastAPI app (called from `backend/main.py` for each app)."""
    app.add_middleware(OperatorDoorMiddleware, app_name=app_name)


__all__ = ["CALLER_BY_KEY", "REPEAT_SEC", "OperatorDoorMiddleware", "door_key", "install"]
