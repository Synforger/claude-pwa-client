"""The patrol that delivers what `tabs report` and `tabs send` kept while the backend did not answer: once after the
backend starts and then on an interval, it reads the kept messages oldest first and delivers each (`spool_redeliver.py`).
A message that was delivered, or may have been (`agent_message_unconfirmed`), is deleted; one whose cause passes (a tab not
ready, the guard not running) stays for the next look, and the messages after it for the same tab wait for it; one that
was refused for good or kept longer than `spool_judgement.EXPIRY_SEC` is deleted and its sender told (`spool_refusal.py`).
One look runs at a time. Started with the backend after `forget_in_flight`, which drops the ids a dead delivery left in
flight.

`CPC_CLI_SPOOL_INTERVAL_SEC` sets both the first wait and the interval, for tests of the whole path.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time

from backend._common.state import sessions_meta
from backend.cli_spool import spool_judgement, spool_refusal, spool_store
from backend.cli_spool.spool_notice import EXPIRED, REFUSED
from backend.cli_spool.spool_redeliver import redeliver

logger = logging.getLogger(__name__)

# How long after the backend starts the first look is made (= not while it is still starting), and how often after that.
STARTUP_DELAY_SEC = 30.0
INTERVAL_SEC = 30.0
# One look at a time: the look of the next interval waits for the end of the one that runs.
_lock = asyncio.Lock()


def _interval_sec(default: float) -> float:
    try:
        return float(os.environ.get("CPC_CLI_SPOOL_INTERVAL_SEC", default))
    except ValueError:
        return default


async def tick(now: float | None = None) -> None:
    """Look at the kept messages once, oldest first. Does nothing when a look is running."""
    if _lock.locked():
        return
    async with _lock:
        now = time.time() if now is None else now
        waiting_tabs: set[str] = set()
        for message in await asyncio.to_thread(spool_store.pending):
            if message["to"] in waiting_tabs:
                continue
            if not await _look_at(message, now):
                waiting_tabs.add(message["to"])


async def _look_at(message: dict, now: float) -> bool:
    """Deliver one kept message and settle its file. False when it stays kept (so that later ones for the same tab wait)."""
    if message["from"] not in sessions_meta:
        await asyncio.to_thread(spool_store.remove, message["message_id"])
        logger.info("kept message %s: its sender %s is gone, dropped", message["message_id"], message["from"])
        return True
    if spool_judgement.is_expired(message, now):
        await asyncio.to_thread(spool_store.remove, message["message_id"])
        await spool_refusal.tell_refusal(message, EXPIRED)
        logger.info("kept message %s to %s: waited too long, dropped", message["message_id"], message["to"])
        return True
    result = await redeliver(message)
    if result.outcome == spool_judgement.TRY_LATER:
        logger.info("kept message %s to %s: not delivered yet (%s), kept", message["message_id"], message["to"],
                    result.code or "no code")
        return False
    await asyncio.to_thread(spool_store.remove, message["message_id"])
    if result.outcome == spool_judgement.REFUSED:
        await spool_refusal.tell_refusal(message, REFUSED, result.detail, result.code)
    logger.info("kept message %s to %s: %s %s", message["message_id"], message["to"], result.outcome, result.code)
    return True


async def spool_loop() -> None:
    """Look at the kept messages `STARTUP_DELAY_SEC` after the backend starts, then every `INTERVAL_SEC`."""
    delay, interval = _interval_sec(STARTUP_DELAY_SEC), _interval_sec(INTERVAL_SEC)
    logger.info("cli_spool loop started (first look in %.0fs, then every %.0fs)", delay, interval)
    try:
        await asyncio.sleep(delay)
        while True:
            try:
                await tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("cli_spool loop iteration failed")
            await asyncio.sleep(interval)
    except asyncio.CancelledError:
        logger.info("cli_spool loop cancelled")
        raise
