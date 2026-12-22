"""Watch the doors that are the operator's. Nothing is refused.

Which doors are the operator's comes from the ledger of the contracts (the `caller` field of
`contracts/schema/http-endpoints.yaml` and `ws-channels.yaml`), read here through the generated tables. A request to one
of them that carries no `Authorization` header leaves one line, at most one per door and User-Agent in ten minutes; the
header's value is not read. The line holds the template of the route, never the real path.

A door the ledger marks `alert_from_program` is watched one step further: a call from a program on this machine that the
door does not declare tells the operator (`operator_door_alert.py`), whatever header it carries.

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
from backend._common.paths import LOGS_DIR
from backend._generated.http_endpoints import ALERT_PROGRAMS_BY_DOOR as HTTP_ALERT_PROGRAMS_BY_DOOR
from backend._generated.http_endpoints import CALLER_BY_DOOR as HTTP_CALLER_BY_DOOR
from backend._generated.ws_channels import ALERT_PROGRAMS_BY_DOOR as WS_ALERT_PROGRAMS_BY_DOOR
from backend._generated.ws_channels import CALLER_BY_DOOR as WS_CALLER_BY_DOOR
from backend.observability.operator_door_alert import OperatorDoorAlert
from backend.observability.operator_door_alert_log import OperatorDoorAlertLog
from backend.observability.repeat_limiter import REPEAT_SEC, RepeatLimiter
from backend.observability.request_origin import method_label, route_label

logger = logging.getLogger(__name__)

OPERATOR = "operator"
# How much of the User-Agent is logged.
MAX_USER_AGENT_LENGTH = 80

_PARAMETER_RE = re.compile(r"\{[^}]*\}")


def door_key(app_name: str, method: str, template: str) -> tuple[str, str, str]:
    """A door without the names of its path parameters, so the ledger's `{sid}` meets the route's `{session_id}`."""
    return app_name, method, _PARAMETER_RE.sub("{}", template)


CALLER_BY_KEY = {
    door_key(*door): caller for door, caller in {**HTTP_CALLER_BY_DOOR, **WS_CALLER_BY_DOOR}.items()
}
# The doors that tell the operator of a call from a program on this machine, with the programs each declares.
ALERT_PROGRAMS_BY_KEY = {
    door_key(*door): programs
    for door, programs in {**HTTP_ALERT_PROGRAMS_BY_DOOR, **WS_ALERT_PROGRAMS_BY_DOOR}.items()
}


class OperatorDoorMiddleware:
    """Pure ASGI middleware: forwards everything unchanged, and watches a request to an operator's door once the router
    has chosen the route (at the first send, or at the end when nothing was sent): a request without a credential
    leaves a log line, and a call from a program on this machine to a door marked `alert_from_program` tells the
    operator.
    """

    def __init__(self, app: ASGIApp, *, app_name: str, clock: Callable[[], float] = time.monotonic,
                 alert: OperatorDoorAlert | None = None) -> None:
        self.app = app
        self._app_name = app_name
        self._limiter = RepeatLimiter(clock=clock)
        self._alert = alert or OperatorDoorAlert(log=OperatorDoorAlertLog(LOGS_DIR), clock=clock)
        self._is_failure_logged = False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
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
            key = door_key(self._app_name, method, template)
            if CALLER_BY_KEY.get(key) != OPERATOR:
                return
            user_agent = _user_agent_label(_header(scope, b"user-agent"))
            if _header(scope, b"authorization") is None and self._limiter.is_due((method, template, user_agent)):
                logger.info("operator door without credential: method=%s path=%s ua=%s from=%s",
                            method, template, user_agent, _source_label(scope))
            declared_programs = ALERT_PROGRAMS_BY_KEY.get(key)
            if declared_programs is not None:
                self._alert.notify(scope, method=method, template=template, user_agent=user_agent,
                                   declared_programs=declared_programs)
        except Exception as error:  # the record must never fail a request; it is logged once instead
            if not self._is_failure_logged:
                self._is_failure_logged = True
                logger.warning("operator door record failed, requests go on unchanged", exc_info=error)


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


__all__ = ["ALERT_PROGRAMS_BY_KEY", "CALLER_BY_KEY", "REPEAT_SEC", "OperatorDoorMiddleware", "door_key", "install"]
