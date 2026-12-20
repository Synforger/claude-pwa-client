"""Sends a tab a message the client wrote itself, starting the tab's claude first when it is asleep or not yet
listening. The same way a message from another tab reaches it (`routes/agent_messages.py`), so that no second way of
waking a tab exists. A tab set up for a program to ask (`"ask": true`) is never typed into: the program asks again
itself, and a "carry on" there would answer a question already given up and take the next ask's `Stop`.

A tab that sleeps, or has no claude, with no account clear for it to run on is not woken either: the client's
requests (stop, carry on, limit lifted) are only right when they arrive at once, and a claude started on an account at
its line would use that account's usage and lose the mark the hold keeps for the tab. The gate answers `Stage.GATED`,
and the caller asks again at its next look. A fact of the client's (a child stopped) is kept for such a tab instead
(`account_hold/hold_mail.py`).

Used by the patrols that write to tabs: `account_fallback/`, `account_hold/`, `limit_resume/` and `child_watch/`.
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import HTTPException

from backend._internal.stop_signal import BackendStopping
from backend.routes.agent_messages import deliver_staged, wake_tab
from backend.terminal.receipt import Stage
from backend.terminal.session_resolver import takes_asks

logger = logging.getLogger(__name__)


async def send_to_tab(session_id: str, text: str, *, hold: bool = False, sender: str | None = None) -> Stage:
    """Type `text` into the tab as a message and press Enter. `Stage.DELIVERED` (true) when the tab took it;
    `Stage.GATED` when no account is clear for the tab and nothing was tried; `Stage.NOT_TYPED` (with the reason in the
    log) when nothing was typed (its claude could not be started, or was not listening); `Stage.MAYBE_TYPED` when the
    text may be in the tab (its row did not show, the typing stopped part way, the backend stopped after it). A tab set
    up for asks is left as it is and counts as told (`DELIVERED`), so that no sender keeps a debt to it. `hold` and
    `sender` are for a message of another tab handed over from the kept ones: a window open on the tab keeps it
    (`deliver_message`)."""
    if takes_asks(session_id):
        logger.info("client message: not typed into a tab set up for asks session=%s", session_id)
        return Stage.DELIVERED
    # Imported here: the account hold imports the account fallback, which sends its messages through this module.
    from backend.account_hold import hold_mail  # noqa: PLC0415
    if await asyncio.to_thread(hold_mail.no_account_clear, session_id):
        logger.info("client message: no account is clear; not sent session=%s", session_id)
        return Stage.GATED
    try:
        woke = await wake_tab(session_id)
    except HTTPException as error:                      # the tab was not started: nothing was typed
        logger.warning("client message: the tab did not take the message session=%s: %s", session_id, error.detail)
        return Stage.NOT_TYPED
    except BackendStopping:
        logger.info("client message: the backend is stopping; the tab was not waited for session=%s", session_id)
        return Stage.NOT_TYPED
    try:
        delivery = await deliver_staged(session_id, text, woke, hold=hold, sender=sender)
    except HTTPException as error:                      # `pty_send` raised: the text may be in the tab
        logger.warning("client message: the tab did not take the message session=%s: %s", session_id, error.detail)
        return Stage.MAYBE_TYPED
    if delivery.stop is not None:
        logger.info("client message: the backend is stopping; the message may have been typed=%s session=%s",
                    delivery.stage is Stage.MAYBE_TYPED, session_id)
    elif delivery.error is not None:
        logger.warning("client message: the tab did not take the message session=%s stage=%s: %s", session_id,
                       delivery.stage.value, delivery.error[2])
    return delivery.stage
