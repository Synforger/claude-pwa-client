"""Runs a coroutine to its end on a loop of its own, for the tests that have no async runner. The loop is closed and
never made the thread's current loop, so a test run first or last leaves the loops other tests look for as they were."""
from __future__ import annotations

import asyncio
from typing import Any, Coroutine


def run(coroutine: Coroutine[Any, Any, Any]) -> Any:
    """The result of `coroutine`, run to its end."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coroutine)
    finally:
        loop.close()


def run_and_settle(coroutine: Coroutine[Any, Any, Any]) -> Any:
    """The result of `coroutine`, run to its end together with the tasks it started and did not wait for."""
    async def settle() -> Any:
        result = await coroutine
        others = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
        await asyncio.gather(*others)
        return result
    return run(settle())
