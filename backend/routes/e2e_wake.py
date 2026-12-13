"""A wake that takes a while, for the playwright scenarios (`CPC_E2E=1` only). The test backend has no claude, so waking a tab ends at once; a scenario
that has to see what the screen does while a tab is being woken sets a delay (`POST /debug/e2e/wake-delay`), and the next wake waits that long and
then ends as a real one does: the tab's sleep mark is gone and the lists are told. Used by `routes/agent_messages.py` and `routes/debug_e2e.py`.
"""
from __future__ import annotations

import asyncio
import os

from backend._common.state import save_sessions_meta, sessions_meta, sessions_overview

_delay_seconds = 0.0


def set_delay(seconds: float) -> None:
    """The seconds the next wakes take (0 for none)."""
    global _delay_seconds
    _delay_seconds = max(0.0, seconds)


async def simulate(tab_id: str) -> bool:
    """Take the delay for a wake of `tab_id`. → True when it was taken (the tab is then awake), False when no delay is set or the process is not a test backend."""
    if os.environ.get("CPC_E2E") != "1" or _delay_seconds <= 0:
        return False
    await asyncio.sleep(_delay_seconds)
    meta = sessions_meta.get(tab_id)
    if meta is not None and meta.sleep is not None:
        meta.sleep = None
        save_sessions_meta()
    sessions_overview.notify()
    return True
