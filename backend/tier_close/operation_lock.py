"""One closing or reopening of a tier at a time: each changes the tab list and moves a folder, and a second one over the same tier would
look at a folder that is half moved. Used by `close_sequence` and `reopen_sequence`.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from backend.tier_close import refusals

_running = asyncio.Lock()


@asynccontextmanager
async def exclusive() -> AsyncIterator[None]:
    """Hold the lock for the body, or refuse with `tier_close_busy` at once when another operation holds it."""
    if _running.locked():
        refusals.busy()
    async with _running:
        yield
