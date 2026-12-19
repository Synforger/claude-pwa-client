"""What is done when a kept message is refused for good or runs out of time: the sender is told (D3 of the design), and
for a report the child's memo goes back to the state it had before the report (only if nothing changed it since) and the
parent is told that the report did not come.

A notice is not a message of a tab, so it does not go through the guard (as the notices of `peers/outbox_notify.py`); it
wakes a tab that sleeps, because a sender that is not told keeps waiting for an answer.

Used by `spool_patrol.py`.
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import HTTPException

from backend._common.state import sessions_meta
from backend.child_watch.child_memo import UNKNOWN, memo_state, save_memo_state
from backend.child_watch.child_work import memo_of
from backend.cli_spool import spool_notice
from backend.cli_spool.spool_judgement import REPORT

logger = logging.getLogger(__name__)


async def tell_refusal(message: dict, event: str, detail: str = "", code: str = "") -> None:
    """Answer a kept `message` that cannot be delivered (`spool_notice.REFUSED` or `EXPIRED`): put the memo of a reporting
    child back, tell the sender, and tell the parent of a report."""
    if message["kind"] == REPORT:
        await asyncio.to_thread(_put_memo_back, message)
    await _tell(message["from"], spool_notice.notice_envelope(event, message, detail, code), message)
    if message["kind"] == REPORT:
        await _tell(message["to"], spool_notice.notice_envelope(event, message, detail, code, for_parent=True), message)


def _put_memo_back(message: dict) -> None:
    """The state line of the child's memo back to what it was before the report, unless something else set it since
    (a report that did not arrive must not leave the child marked as done, and a state the parent's next message or the
    agent wrote is not ours to undo). Blocking (files)."""
    meta = sessions_meta.get(message["from"])
    path = memo_of(meta) if meta is not None else None
    before = message.get("parent_state_before")
    if path is None or not before or before == UNKNOWN or memo_state(path) != message.get("reported_state"):
        return
    try:
        save_memo_state(path, before)
    except (OSError, UnicodeDecodeError):
        logger.warning("kept report %s: the memo of %s could not be put back", message["message_id"], message["from"])


async def _tell(tab_id: str, notice: str, message: dict) -> None:
    """Type `notice` into the tab, waking it when it sleeps. A tab that is gone, or does not take it, leaves the notice in
    the log."""
    # Imported here: the message routes import the packages that import this one.
    from backend.routes.agent_messages import deliver_or_keep  # noqa: PLC0415
    if tab_id not in sessions_meta:
        logger.info("kept message %s: %s is gone, so it was not told: %s", message["message_id"], tab_id,
                    notice.splitlines()[-2])
        return
    try:
        await deliver_or_keep(tab_id, notice)
    except HTTPException as error:
        logger.warning("kept message %s: %s did not take the notice: %s", message["message_id"], tab_id, error.detail)
