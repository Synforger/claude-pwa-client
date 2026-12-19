"""The memory loop of the sleep: reads the operating system's memory pressure level every `MEMORY_TICK_SEC`, decides when
the machine is short of memory, and then puts one quiet tab to sleep. It is outside the sleep patrol's look
(`sleep_patrol.py`), which goes over every tab one after the other and, under a heavy load, takes minutes: a level read
at the end of such a look came too late to put anything to sleep before the machine went down.

This loop is the only writer of the short-of-memory mark and of the `sleep: memory level=` log line. The patrol only
reads the swap (`memory_sensor.read_memory`) and hands this loop what it found: the tabs that may sleep now
(`set_candidates`, one value replaced at the end of each look) and the swap it read (`note_swap`, for the log line).

The level is read with one system call (`machine_load/memory_level.py`), on the event loop, so no thread or process is
waited for. Short of memory is decided by `sleep_judgement.is_short_of_memory`. A choice starts when the machine is short
of memory, none runs, and the last one ended `TICK_SEC` or more ago with two new readings at warning or above since. It
runs as a task of its own and the loop goes on reading: it tries the candidates, the one quiet the longest first, up to
`CHOICE_TABS_MAX`, and stops at the first that sleeps. A tab that did not sleep is left out until the level goes under
warning.

Started by `backend/main.py` (`memory_loop`); the warm reads `is_short`, through `sleep_patrol.machine_is_short_of_memory`.
"""
from __future__ import annotations

import asyncio
import logging
import time

from backend.machine_load.memory_level import read_level
from backend.rollover.rollover import TICK_SEC
from backend.sleep.memory_sensor import MemoryFacts
from backend.sleep.sleep_judgement import (MEMORY_TICK_SEC, PRESSURE_WARNING_LEVEL, LevelReading, PressureCandidate,
                                           is_short_of_memory, quietest_first)
from backend.sleep.sleeper import put_to_sleep

logger = logging.getLogger(__name__)

# How many candidates one choice tries before it ends.
CHOICE_TABS_MAX = 3
# The clock of the readings (replaced by the tests).
_clock = time.monotonic

# The reading the next one is paired with (= kept while the next comes sooner than `MEMORY_TICK_SEC`).
_previous: LevelReading | None = None
# The level the log line last wrote, and the swap the patrol last read (= what the line carries besides the level).
_logged_level: int | None = None
_swap = MemoryFacts()
# Whether the machine is short of memory as of the last reading (= read by the warm, which types nothing meanwhile).
_short = False
# Readings at warning or above since the last choice ended, and when it ended (None = no choice yet).
_fresh_readings = 0
_choice_ended_at: float | None = None
# The tabs that may sleep now, as the last look of the patrol found them.
_candidates: tuple[PressureCandidate, ...] = ()
# The tabs that were tried in this pressure and did not sleep, and the choice that is running.
_fallen: set[str] = set()
_choice: asyncio.Task | None = None


def is_short() -> bool:
    """Whether the last reading found the machine short of memory."""
    return _short


def set_candidates(candidates: tuple[PressureCandidate, ...]) -> None:
    """Replace the tabs the next choice picks from with those the last look of the patrol found may sleep now."""
    global _candidates
    _candidates = candidates


def note_swap(facts: MemoryFacts) -> None:
    """Keep the swap the patrol read, for the `memory level=` line."""
    global _swap
    _swap = facts


async def look_once() -> asyncio.Task | None:
    """Read the level once, write it to the log when it changed, decide whether the machine is short of memory and
    start a choice when it is due. → the choice started, None when none was."""
    global _previous, _short, _fresh_readings
    reading = LevelReading(read_level(), _clock())
    _write_level(reading.level)
    _short = is_short_of_memory(_previous, reading)
    if _previous is None or reading.at - _previous.at >= MEMORY_TICK_SEC:
        _previous = reading
    if reading.level is not None and reading.level >= PRESSURE_WARNING_LEVEL:
        _fresh_readings += 1
    else:
        _fresh_readings = 0
        _fallen.clear()
    if _short and _is_choice_due(reading.at):
        return _start_choice()
    return None


async def memory_loop(interval_sec: float = MEMORY_TICK_SEC) -> None:
    """Read the level every `interval_sec`, the first time at once."""
    logger.info("memory_loop started (interval=%ds)", interval_sec)
    try:
        while True:
            try:
                await look_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("memory_loop iteration failed")
            await asyncio.sleep(interval_sec)
    except asyncio.CancelledError:
        if _choice is not None:
            _choice.cancel()
        logger.info("memory_loop cancelled")
        raise


def _write_level(level: int | None) -> None:
    """Write the level and the swap to the log when the level is not the one written last."""
    global _logged_level
    if level == _logged_level:
        return
    _logged_level = level
    logger.info("sleep: memory level=%s swapins_mb=%s swap_used_mb=%s", level,
                None if _swap.swapins_mb is None else round(_swap.swapins_mb),
                None if _swap.swap_used_mb is None else round(_swap.swap_used_mb))


def _is_choice_due(now: float) -> bool:
    """Whether a choice may start: none runs, and the last one ended `TICK_SEC` ago or more with two readings at warning
    or above since (= the level did not come down with the tab it put to sleep; a tab takes a while to give its memory)."""
    if _choice is not None and not _choice.done():
        return False
    if _choice_ended_at is None:
        return True
    return now - _choice_ended_at >= TICK_SEC and _fresh_readings >= 2


def _start_choice() -> asyncio.Task:
    global _choice
    _choice = asyncio.create_task(_choose(_candidates))
    return _choice


async def _choose(candidates: tuple[PressureCandidate, ...]) -> None:
    """Put to sleep the first of the candidates that sleeps, quiet the longest first, trying `CHOICE_TABS_MAX` at most."""
    global _candidates
    try:
        ordered = quietest_first(candidates, frozenset(_fallen))
        if not ordered:
            logger.info("sleep: pressure with no candidates")
        for candidate in ordered[:CHOICE_TABS_MAX]:
            if await put_to_sleep(candidate.session_id, candidate.pressure_minutes, pressure=True):
                _candidates = tuple(kept for kept in _candidates if kept.session_id != candidate.session_id)
                break
            _fallen.add(candidate.session_id)
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("sleep: the choice under pressure failed")
    finally:
        _end_choice()


def _end_choice() -> None:
    global _choice_ended_at, _fresh_readings
    _choice_ended_at = _clock()
    _fresh_readings = 0
