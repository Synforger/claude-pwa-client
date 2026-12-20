"""The timer that looks at the requests made for the operator (`doors/check_door.py`), in the backend's own event loop (what one look does is given by `loops.py`, which holds the mouths): once soon after the start, then every ten minutes,
the requests whose `done_check` holds are closed and the requests open the day after their due are asked about. Only the books this machine holds are looked at, so a request made
on the other machine is looked at by that machine's backend. Started by `loops.start_loops()`.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

logger = logging.getLogger(__name__)

# How long after the start the first look is (the tabs of the backend are known by then), and how often it looks after.
CHECK_FIRST_LOOK_SEC = 60.0
CHECK_PATROL_INTERVAL_SEC = 600.0

# What one look does: close the requests whose check holds and ask about the late ones. → how many it closed or asked about.
LookInBooks = Callable[[], Awaitable[int]]


async def check_loop(look: LookInBooks, *, first_look_sec: float = CHECK_FIRST_LOOK_SEC,
                     interval_sec: float = CHECK_PATROL_INTERVAL_SEC) -> None:
    """Look after `first_look_sec`, then every `interval_sec` seconds. A look that fails is logged and the next one is tried."""
    logger.info("deck check loop started (first look in %ss, then every %ss)", first_look_sec, interval_sec)
    try:
        await asyncio.sleep(first_look_sec)
        while True:
            try:
                done = await look()
                if done:
                    logger.info("deck check loop: %d requests closed or asked about", done)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("deck check loop iteration failed")
            await asyncio.sleep(interval_sec)
    except asyncio.CancelledError:
        logger.info("deck check loop cancelled")
        raise
