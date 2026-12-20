"""Tells the tab that wrote a kept message what became of it. A tab whose claude is running is told at once, whatever
became of the message. A tab that is asleep or has no claude is told only when the message did not arrive (it was refused
or it expired: the answer it waits for will not come), and then by the messages kept for the tab, which wake it once an
account is clear for it; that the message arrived stays in the backend's log, since the answer comes as a message of the
other tab. The notice hands the tab no work (= a parent's child is not set back to working by it).

Used by `outbox_flush.py`.
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import HTTPException

from backend._common.state import sessions_meta
from backend._internal.stop_signal import BackendStopping
from backend.peers.outbox_notice import DELIVERED

logger = logging.getLogger(__name__)


async def notify_sender(entry: dict, notice: str, event: str) -> bool:
    """Tell the tab that wrote the kept message `entry` what became of it (`event`: one of `outbox_notice.DELIVERED`,
    `REFUSED`, `UNCONFIRMED`, `EXPIRED`), in `notice`. True when the tab took it, or when the messages kept for it do; False (with the
    notice in the log) when that tab is gone, is not told by the rules above, or did not take it."""
    # Imported here: the message routes use this package to send to another machine.
    from backend.account_hold.hold_mail import keep_and_deliver  # noqa: PLC0415
    from backend.routes.agent_messages import _tab_running, deliver_message  # noqa: PLC0415
    tab_id = entry["from_session"]
    if tab_id not in sessions_meta:
        _log_untold(entry, notice, "is gone")
        return False
    if not await asyncio.to_thread(_tab_running, tab_id):
        if event == DELIVERED:
            _log_untold(entry, notice, "is not running")
            return False
        return bool((await keep_and_deliver(tab_id, notice, None))["ok"])
    try:
        result = await deliver_message(tab_id, notice, woke=False)
    except HTTPException as error:
        logger.warning("kept message %s: its sender %s did not take the notice: %s", entry["id"], tab_id, error.detail)
        return False
    except BackendStopping:
        logger.info("kept message %s: the backend is stopping; its sender %s was not waited for", entry["id"], tab_id)
        return False
    return bool(result.get("ok"))


def _log_untold(entry: dict, notice: str, why: str) -> None:
    """Write to the log what a sender that is not told would have read."""
    logger.info("kept message %s to %s:%s: its sender %s %s, so it was not told: %s", entry["id"], entry["peer"],
                entry["to"], entry["from_session"], why, notice.splitlines()[-2])
