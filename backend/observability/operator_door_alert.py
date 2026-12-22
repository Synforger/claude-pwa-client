"""Tell the operator when a program on this machine calls a door that only the operator uses. Nothing is refused.

`operator_door.py` finds the door in the ledger (`alert_from_program` in `contracts/schema/http-endpoints.yaml` and
`ws-channels.yaml`) and calls `notify`. A call from a program on this machine that is not one the door declares
(`declared_programs`, marked by the header `PROGRAM_HEADER`) leaves one example line in `operator-door-alerts.jsonl` and
sends one push to the operator's devices, at most once in ten minutes for the same door and User-Agent. A call that
`tailscale serve` handed on (the operator's screen, the other machine) is not told.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import datetime

from starlette.types import Scope

from backend._common.local_door import from_this_machine_scope
from backend._generated.http_endpoints import PROGRAM_HEADER
from backend.observability.operator_door_alert_log import OperatorDoorAlertLog
from backend.observability.repeat_limiter import RepeatLimiter

logger = logging.getLogger(__name__)

PUSH_TITLE = "操作者以外が操作の口を打ちました"
SOURCE = "loopback"


async def broadcast_to_operator(message: str, title: str) -> None:
    """Send the push to every registered device (imported here: the push module loads the whole backend's state)."""
    from backend.push.push import broadcast_push

    await broadcast_push(message, title)


class OperatorDoorAlert:
    def __init__(
        self,
        *,
        log: OperatorDoorAlertLog,
        send_push: Callable[[str, str], Awaitable[None]] = broadcast_to_operator,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = lambda: datetime.now().astimezone(),
    ) -> None:
        self._log = log
        self._send_push = send_push
        self._now = now
        self._limiter = RepeatLimiter(clock=clock)
        self._pending: set[asyncio.Task] = set()

    def notify(self, scope: Scope, *, method: str, template: str, user_agent: str,
               declared_programs: tuple[str, ...]) -> None:
        """Tell the operator of this call, unless it is not from a program on this machine, a declared program made
        it, or the same door and User-Agent were told within ten minutes. Returns at once; the telling goes on in the
        background."""
        if not from_this_machine_scope(scope) or _program_of(scope) in declared_programs:
            return
        if not self._limiter.is_due((method, template, user_agent)):
            return
        task = asyncio.get_running_loop().create_task(self._tell(self._now(), method, template, user_agent))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    async def wait_for_pending(self) -> None:
        """Wait until every telling that has begun is over (a test reads the file and the push after this)."""
        while self._pending:
            await asyncio.gather(*self._pending)

    async def _tell(self, at: datetime, method: str, template: str, user_agent: str) -> None:
        try:
            await asyncio.to_thread(self._log.add, time=at.isoformat(timespec="seconds"), method=method,
                                    door=template, user_agent=user_agent, source=SOURCE)
        except Exception:  # the push still goes
            logger.warning("operator door alert: the example was not written to %s", self._log.path, exc_info=True)
        try:
            await self._send_push(f"{method} {template} / {user_agent} / {at:%H:%M:%S}", PUSH_TITLE)
        except Exception:
            logger.warning("operator door alert: the push was not sent", exc_info=True)


def _program_of(scope: Scope) -> str | None:
    raw = next((value for name, value in scope.get("headers") or () if name == PROGRAM_HEADER.encode()), None)
    return raw.decode("latin-1") if raw is not None else None
