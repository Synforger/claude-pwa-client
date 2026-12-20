"""The timer of the look at the requests made for the operator: it looks once after the first wait and then every interval, a look that fails does not stop it, and it stops when cancelled."""
from __future__ import annotations

import asyncio

import pytest

from backend.deck import check_loop


def test_it_looks_after_the_first_wait_then_every_interval_and_goes_on_after_a_look_that_failed() -> None:
    looks: list[int] = []

    async def look() -> int:
        looks.append(len(looks))
        if len(looks) == 2:
            raise RuntimeError("one look failed")
        return 1

    async def run() -> None:
        task = asyncio.create_task(check_loop.check_loop(look, first_look_sec=0.01, interval_sec=0.01))
        while len(looks) < 4:
            await asyncio.sleep(0.005)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(asyncio.wait_for(run(), 5))
    assert len(looks) >= 4


def test_the_interval_is_ten_minutes() -> None:
    assert check_loop.CHECK_PATROL_INTERVAL_SEC == 600.0
