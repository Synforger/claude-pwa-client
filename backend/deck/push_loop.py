"""The timer of the push to the operator's device: look once soon after the start (what was in the books is marked then, not sent) and then
every minute, so that what comes within one minute goes as one message (`doors/push_look.py`). No new resident: the task runs in
the backend's own loop. Started by `loops.py`, which gives it the look (the doors are loaded there).
"""
from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

logger = logging.getLogger(__name__)

PUSH_FIRST_LOOK_SEC = 45.0
PUSH_LOOK_INTERVAL_SEC = 60.0

# What one look does. → how many lines it told.
Look = Callable[[], Awaitable[int]]


async def push_loop(look: Look, first_look_sec: float = PUSH_FIRST_LOOK_SEC,
                    interval_sec: float = PUSH_LOOK_INTERVAL_SEC) -> None:
    """Look after `first_look_sec`, then every `interval_sec` seconds, and tell the operator's device what is new."""
    logger.info("deck push loop started (first look in %ss, then every %ss)", first_look_sec, interval_sec)
    try:
        await asyncio.sleep(first_look_sec)
        while True:
            try:
                told = await look()
                if told:
                    logger.info("deck push loop: %d told", told)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("deck push loop iteration failed")
            await asyncio.sleep(interval_sec)
    except asyncio.CancelledError:
        logger.info("deck push loop cancelled")
        raise
