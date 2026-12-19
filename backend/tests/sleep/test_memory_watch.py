"""The memory loop of the sleep (`sleep/memory_watch.py`): it reads the pressure level every `MEMORY_TICK_SEC`, outside
the patrol's look, decides when the machine is short of memory and puts one tab to sleep at a time, without waiting for
the sleep and without sticking to a tab that does not sleep. The clock, the level and the sleep are replaced."""
from __future__ import annotations

import asyncio
import itertools
import logging

import pytest

from backend.sleep import memory_watch as watch
from backend.sleep.memory_sensor import MemoryFacts
from backend.sleep.sleep_judgement import MEMORY_TICK_SEC, PressureCandidate
from backend.tests.async_run import run

TICK = MEMORY_TICK_SEC


class World:
    """The clock, the level read and the tabs the sleep is asked for (with whether each sleeps)."""

    def __init__(self, monkeypatch):
        self.now, self.level, self.asked, self.sleeps = 1000.0, 1, [], {}
        self.gate: asyncio.Event | None = None
        self.failure: Exception | None = None
        monkeypatch.setattr(watch, "_clock", lambda: self.now)
        monkeypatch.setattr(watch, "read_level", lambda: self.level)
        monkeypatch.setattr(watch, "put_to_sleep", self._put_to_sleep)
        for name, value in (("_previous", None), ("_logged_level", None), ("_swap", MemoryFacts()), ("_short", False),
                            ("_fresh_readings", 0), ("_choice_ended_at", None), ("_candidates", ()), ("_choice", None)):
            monkeypatch.setattr(watch, name, value)
        monkeypatch.setattr(watch, "_fallen", set())

    async def _put_to_sleep(self, session_id, minutes, **flags):
        self.asked.append((session_id, minutes, flags))
        if self.gate is not None:
            await self.gate.wait()
        if self.failure is not None:
            raise self.failure
        return self.sleeps.get(session_id, True)

    async def read(self, level: int | None, after: float = TICK) -> asyncio.Task | None:
        """Read `level` `after` seconds after the last reading; → the choice it started, finished."""
        self.now += after
        self.level = level
        choice = await watch.look_once()
        if choice is not None:
            await choice
        return choice

    def slept(self) -> list[str]:
        return [session_id for session_id, _minutes, _flags in self.asked if self.sleeps.get(session_id, True)]


@pytest.fixture
def world(monkeypatch):
    return World(monkeypatch)


def _tabs(*names: str, quiet: float = 30.0) -> tuple[PressureCandidate, ...]:
    return tuple(PressureCandidate(name, quiet - index, 10) for index, name in enumerate(names))


def test_a_machine_short_of_memory_sleeps_one_tab_at_a_time_a_minute_apart_not_one_per_reading(world):
    async def scenario():
        watch.set_candidates(_tabs("a", "b", "c"))
        assert await world.read(4) is None                     # the first reading has none to pair with
        await world.read(4)                                    # t=15: short → a, which ends at once
        for _ in range(3):                                     # t=30, 45, 60: still short, the minute not yet out
            assert await world.read(4) is None
        assert world.slept() == ["a"]
        await world.read(4)                                    # t=75: a minute since the sleep ended
        assert world.slept() == ["a", "b"]
    run(scenario())


def test_the_choice_runs_with_the_pressure_minutes_of_the_candidate_and_marks_the_sleep_as_one_of_pressure(world):
    async def scenario():
        watch.set_candidates((PressureCandidate("a", 30.0, 7),))
        await world.read(2)
        await world.read(2)
    run(scenario())
    assert world.asked == [("a", 7, {"pressure": True})]


def test_one_reading_at_warning_or_a_reading_that_came_down_sleeps_nobody(world):
    async def scenario():
        watch.set_candidates(_tabs("a"))
        for level in (2, 1, 2, 1, None, 4):
            assert await world.read(level) is None
    run(scenario())
    assert world.asked == [] and not watch.is_short()


def test_a_tab_that_does_not_sleep_is_followed_by_the_next_and_at_most_three_are_tried_in_a_choice(world):
    world.sleeps = {name: False for name in "abcde"}

    async def scenario():
        watch.set_candidates(_tabs("a", "b", "c", "d", "e"))
        await world.read(4)
        await world.read(4)
        assert [asked[0] for asked in world.asked] == ["a", "b", "c"]
        await world.read(4, after=61.0)
        await world.read(4)
        assert [asked[0] for asked in world.asked] == ["a", "b", "c", "d", "e"]   # the ones tried are left out
    run(scenario())


def test_a_tab_that_did_not_sleep_comes_back_once_the_pressure_came_down(world):
    world.sleeps = {"a": False}

    async def scenario():
        watch.set_candidates(_tabs("a"))
        await world.read(4)
        await world.read(4)
        assert [asked[0] for asked in world.asked] == ["a"]
        await world.read(1, after=61.0)                        # the pressure is gone
        await world.read(4)
        await world.read(4)
        assert [asked[0] for asked in world.asked] == ["a", "a"]
    run(scenario())


def test_a_tab_that_slept_is_not_asked_again_by_the_next_choice(world):
    async def scenario():
        watch.set_candidates(_tabs("a", "b"))
        await world.read(4)
        await world.read(4)
        await world.read(4, after=61.0)
        await world.read(4)
        assert [asked[0] for asked in world.asked] == ["a", "b"]
    run(scenario())


def test_with_no_candidate_the_choice_writes_one_line_and_waits_a_minute_like_any_other(world, caplog):
    caplog.set_level(logging.INFO, logger="backend.sleep.memory_watch")

    async def scenario():
        await world.read(4)
        await world.read(4)
        for _ in range(3):
            await world.read(4)
    run(scenario())
    assert [r.getMessage() for r in caplog.records if "no candidates" in r.getMessage()] == [
        "sleep: pressure with no candidates"]


def test_the_loop_does_not_wait_for_the_sleep_and_starts_no_second_while_one_runs(world):
    async def scenario():
        world.gate = asyncio.Event()
        watch.set_candidates(_tabs("a", "b"))
        await world.read(4)
        world.now, world.level = world.now + TICK, 4
        choice = await watch.look_once()                       # returns at once although the sleep is not over
        assert choice is not None and not choice.done()
        world.now += TICK
        assert await watch.look_once() is None                 # one at a time on the machine, short as it still is
        assert watch.is_short()
        world.gate.set()
        await choice
        assert [asked[0] for asked in world.asked] == ["a"]
    run(scenario())


def test_a_choice_that_fails_ends_and_is_logged_and_the_next_reading_goes_on(world, caplog):
    world.failure = RuntimeError("tmux is gone")

    async def scenario():
        watch.set_candidates(_tabs("a"))
        await world.read(4)
        await world.read(4)
        assert watch._choice.done() and watch._choice_ended_at is not None
    run(scenario())
    assert "the choice under pressure failed" in caplog.text


@pytest.mark.parametrize("since_end, fresh, due", [(59.0, 5, False), (60.0, 2, True), (100.0, 1, False), (100.0, 0, False)])
def test_the_next_choice_waits_a_minute_and_two_new_readings_at_warning(world, since_end, fresh, due):
    watch._choice_ended_at, watch._fresh_readings = 500.0, fresh
    assert watch._is_choice_due(500.0 + since_end) is due


def test_two_readings_nearer_than_a_tick_are_not_two_and_the_one_a_tick_after_the_first_is(world):
    async def scenario():
        watch.set_candidates(_tabs("a"))
        await world.read(4)                                    # t=15
        assert await world.read(4, after=10.0) is None         # 10 s after: too near to count as another
        assert not watch.is_short()
        await world.read(4, after=5.0)                         # 15 s after the first
        assert watch.is_short() and world.slept() == ["a"]
    run(scenario())


def test_a_reading_older_than_two_ticks_is_thrown_away_and_the_count_starts_again(world):
    async def scenario():
        watch.set_candidates(_tabs("a"))
        await world.read(4)
        assert await world.read(4, after=2 * TICK + 1.0) is None   # the event loop was stopped in between
        assert world.asked == [] and not watch.is_short()
        await world.read(4)
        assert world.slept() == ["a"]
    run(scenario())


def test_only_this_loop_writes_the_memory_level_line_and_only_when_the_level_changes(world, caplog):
    caplog.set_level(logging.INFO, logger="backend.sleep.memory_watch")

    async def scenario():
        watch.note_swap(MemoryFacts(swapins_mb=339.6, swap_used_mb=9866.6))
        for level in (1, 1, 2, 2, 1):
            await world.read(level)
    run(scenario())
    assert [r.getMessage() for r in caplog.records if r.getMessage().startswith("sleep: memory")] == [
        "sleep: memory level=1 swapins_mb=340 swap_used_mb=9867",
        "sleep: memory level=2 swapins_mb=340 swap_used_mb=9867",
        "sleep: memory level=1 swapins_mb=340 swap_used_mb=9867"]


def test_the_first_reading_is_made_at_once_when_the_loop_starts(world):
    async def scenario():
        task = asyncio.create_task(watch.memory_loop(interval_sec=3600))
        await asyncio.sleep(0.05)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    run(scenario())
    assert watch._logged_level == world.level == 1 and watch._previous is not None


def test_a_reading_that_fails_does_not_stop_the_loop(world, monkeypatch, caplog):
    answers = itertools.chain([RuntimeError("no")], itertools.repeat(2))

    def read():
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(watch, "read_level", read)

    async def scenario():
        task = asyncio.create_task(watch.memory_loop(interval_sec=0.01))
        await asyncio.sleep(0.2)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    run(scenario())
    assert "memory_loop iteration failed" in caplog.text and watch._logged_level == 2
