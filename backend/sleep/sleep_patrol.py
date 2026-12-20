"""The sleep patrol: looks over the tabs on the rollover's interval, puts the quiet ones of an agent with a `sleep`
setting to sleep, and takes the sleep mark off a tab whose claude runs again. It also puts to sleep the children that
reported their work done. It also finds the tabs that may sleep after the agent's `pressure_minutes` and hands them to
the memory loop (`memory_watch.py`), which puts one to sleep while the machine is short of memory: this look takes as
long as it takes the tabs, and reads no memory level. Each look writes how long it took, and the swap read back when
there was some.

What a sleep is, and the conditions, are in `docs/reference/sleep.md`. The judgement is `sleep_judgement.py`; the
sleeping itself is `sleeper.py`. A tab wakes by the ordinary start of a tab without a terminal (a message, or the
operator opening it), not by this patrol, which only clears the mark afterwards.
"""
from __future__ import annotations

import asyncio
import logging
import time

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend._common.state import SessionDef, sessions_meta
from backend.child_watch.child_memo import DONE, memo_state
from backend.child_watch.child_work import memo_of
from backend.rollover.rollover import TICK_SEC
from backend.sleep import memory_watch
from backend.sleep.memory_sensor import read_memory
from backend.sleep.record_facts import RecordFacts
from backend.sleep.sleep_judgement import REPORTED_QUIET_MINUTES, PressureCandidate, judge
from backend.sleep.sleep_mark import clear_when_awake
from backend.sleep.sleep_sensors import gather, note_woken, record_facts_of
from backend.sleep.sleep_settings import pressure_minutes, sleep_minutes
from backend.sleep.sleeper import put_to_sleep
from backend.terminal import input_ready

logger = logging.getLogger(__name__)

# The reasons a tab was last left awake for, so that the same reasons are logged once however long they last.
_last_reasons: dict[str, tuple[str, ...]] = {}
# Swap read back since the previous look, in MB, from which a look is written to the log.
SWAPINS_LOG_MB = 1.0


def _log_reasons(session_id: str, reasons: tuple[str, ...]) -> None:
    if _last_reasons.get(session_id) == reasons:
        return
    _last_reasons[session_id] = reasons
    if reasons:
        logger.info("sleep: awake session=%s reasons=%s", session_id, ",".join(reasons))


async def _clear_when_awake(meta: SessionDef) -> None:
    """Take the sleep mark off a tab whose claude runs again when the claude's SessionStart hook did not (= the hook's
    own call is `routes/hooks.py`), and start the tab's quiet time over."""
    if not input_ready.is_ready(meta.id):
        return
    if await clear_when_awake(meta):
        note_woken(meta.id)


async def tick() -> list[str]:
    """Look over every tab once. → the tabs put to sleep."""
    slept: list[str] = []
    candidates: list[PressureCandidate] = []
    for session_id in list(sessions_meta):
        meta = sessions_meta.get(session_id)
        if meta is None:
            continue
        if meta.sleep is not None:
            await _clear_when_awake(meta)
            continue
        minutes = sleep_minutes(session_id)
        if minutes is None:
            _last_reasons.pop(session_id, None)
            continue
        if await asyncio.to_thread(_has_reported, meta):
            if await _sleep_reported(session_id):
                slept.append(session_id)
            continue
        pressure = pressure_minutes(session_id)
        facts = await asyncio.to_thread(gather, session_id, min(minutes, pressure or minutes))
        reasons = judge(facts, minutes)
        _log_reasons(session_id, reasons)
        if not reasons:
            if await put_to_sleep(session_id, minutes):
                slept.append(session_id)
        elif pressure is not None and not judge(facts, pressure):
            candidates.append(PressureCandidate(session_id, facts.quiet_minutes or 0.0, pressure))
    memory_watch.set_candidates(tuple(candidates))
    await _record_swap()
    return slept


def _has_reported(meta: SessionDef) -> bool:
    """Whether the tab is a child whose memo says it reported its work done. Blocking (the memo)."""
    return meta.child and memo_state(memo_of(meta)) == DONE


async def _sleep_reported(session_id: str) -> bool:
    """Put a child that reported its work done to sleep once it answered since it started and was quiet for a while
    (= `sleep_judgement`). A turn a usage limit stopped counts as its break. True when it slept."""
    stopped = (await asyncio.to_thread(_record_of, session_id)).limit_stop is not None
    facts = await asyncio.to_thread(gather, session_id, REPORTED_QUIET_MINUTES, False, stopped, True)
    reasons = judge(facts, REPORTED_QUIET_MINUTES, stopped_by_limit=stopped, reported=True)
    _log_reasons(session_id, reasons)
    return not reasons and await put_to_sleep(session_id, REPORTED_QUIET_MINUTES, reported=True,
                                              stopped_by_limit=stopped)


def _record_of(session_id: str) -> RecordFacts:
    """The facts of the tab's conversation record; empty when it has none or it cannot be read. Blocking."""
    record = jsonl_watcher.get_jsonl_for(session_id)
    try:
        return record_facts_of(record) if record is not None else RecordFacts()
    except OSError:
        return RecordFacts()


async def _record_swap() -> None:
    """Read the swap once per look, give it to the memory loop for its log line, and write it to the log when some was
    read back."""
    memory = await asyncio.to_thread(read_memory)
    memory_watch.note_swap(memory)
    if (memory.swapins_mb or 0.0) >= SWAPINS_LOG_MB:
        logger.info("sleep: memory swapins_mb=%d swap_used_mb=%s", round(memory.swapins_mb),
                    None if memory.swap_used_mb is None else round(memory.swap_used_mb))


def machine_is_short_of_memory() -> bool:
    """Whether the memory loop's last reading found the machine short of memory (= `is_short_of_memory`)."""
    return memory_watch.is_short()


async def sleep_loop(interval_sec: float = TICK_SEC) -> None:
    """Look over the tabs, the first time at once and then every `interval_sec` (= the rollover's interval), and write
    how long each look took."""
    logger.info("sleep_loop started (interval=%ds)", interval_sec)
    try:
        while True:
            started = time.monotonic()
            try:
                await tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("sleep_loop iteration failed")
            _write_look_seconds(time.monotonic() - started, interval_sec)
            await asyncio.sleep(interval_sec)
    except asyncio.CancelledError:
        logger.info("sleep_loop cancelled")
        raise


def _write_look_seconds(took_sec: float, interval_sec: float) -> None:
    """Write how long a look took; a warning when it took longer than the interval (= the tabs are read slowly, which
    is what a machine short of memory does)."""
    if took_sec > interval_sec:
        logger.warning("sleep: look took %.1fs, longer than the interval of %.0fs", took_sec, interval_sec)
    else:
        logger.info("sleep: look took %.1fs", took_sec)
