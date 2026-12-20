"""The warm patrol: looks over the tabs on the rollover's interval and types the warm (`warm_envelope.py`) into each
quiet tab whose prompt cache is about to run out, a few times at most per quiet spell.

What is read is `warm_sensors.py`, the judgement is `warm_judgement.py`, the settings are `warm_settings.py`. A warm is
typed under the tab's claim (`accounts/tab_claim.py`), after the judgement is read once more, so the sleep and the
account patrols never meet it half way. A warm typed that the record does not show yet counts as typed until something
newer reaches the record, and no second one is typed in the meantime (= a warm typed into a menu is not typed
forever). The log says what was typed, what each warm's turn cost, and why a due tab got none; the conditions are in
`docs/reference/cache-warm.md`.
"""
from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

from backend._common import config as _config
from backend._common.state import sessions_meta
from backend.accounts.tab_claim import claimed
from backend.cache_warm import warm_mark, warm_settings
from backend.cache_warm.warm_envelope import warm_envelope
from backend.cache_warm.warm_judgement import ENDING, WarmFacts, is_due, reasons
from backend.cache_warm.warm_sensors import last_answer_usage, read_facts, read_record
from backend.cache_warm.warm_settings import WarmConfig, warm_config
from backend.rollover.rollover import TICK_SEC
from backend.sleep.record_facts import RecordFacts
from backend.terminal.pty_discover import claude_in_pane
from backend.terminal.routes import pty_send

logger = logging.getLogger(__name__)

# The reasons besides the judgement's (= logged as they are).
UNKNOWN_TAB = "unknown_tab"
NOT_DUE = "not_due"

# Per record: when the patrol last typed a warm the record may not show yet, and the count of warms it made.
_typed: dict[str, tuple[float, int]] = {}
# Per tab: the reasons it was last left without a warm, so the same reasons are logged once however long they last.
_last_reasons: dict[str, tuple[str, ...]] = {}
# Per record: the answer after which its warms ran out (= its time), so that is logged once per quiet spell.
_spent: dict[str, float | None] = {}


def _warms(key: str, facts: RecordFacts, now: float) -> tuple[int, float | None]:
    """The warms of this quiet spell, and the minutes since the patrol typed one the record does not show yet (None
    when it shows all). A warm typed is forgotten once the record shows it or anything newer."""
    typed = _typed.get(key)
    if typed is None:
        return facts.warm_count, None
    at, count = typed
    if facts.warm_count >= count or (facts.last_row_at is not None and facts.last_row_at > at):
        del _typed[key]
        return facts.warm_count, None
    return count, (now - at) / 60


def _age_minutes(facts: RecordFacts, now: float) -> float | None:
    return None if facts.last_answer_at is None else (now - facts.last_answer_at) / 60


async def tick(now: float | None = None) -> list[str]:
    """Look over every tab once. → the tabs warmed."""
    warmed: list[str] = []
    records: set[str] = set()
    for session_id in list(sessions_meta):
        meta = sessions_meta.get(session_id)
        config = warm_config(session_id) if meta is not None else None
        if meta is None or config is None:
            continue
        record, facts = await asyncio.to_thread(read_record, meta)
        if record is None:
            continue
        key = str(record)
        records.add(key)
        moment = time.time() if now is None else now
        age = _age_minutes(facts, moment)
        if age is None or age < config.minutes:
            _last_reasons.pop(session_id, None)
            continue
        if await _warm_if_held_by_nothing(meta.id, key, config, record, moment):
            warmed.append(session_id)
    for table in (_typed, _spent):
        for key in [k for k in table if k not in records]:
            del table[key]
    return warmed


async def _warm_if_held_by_nothing(session_id: str, key: str, config: WarmConfig, record: Path, now: float) -> bool:
    """Judge the due tab, and type its warm when nothing holds it back. True when it was typed."""
    held, facts, warms, _full = await _judge(session_id, key, config, record, now)
    if held:
        _log_held(session_id, key, held, facts, warms)
        return False
    with claimed(session_id) as mine:
        if not mine or not await asyncio.to_thread(claude_in_pane, session_id):
            return False
        held, facts, warms, full = await _judge(session_id, key, config, record, time.time())
        if held:
            _log_held(session_id, key, held, facts, warms)
            return False
        return await _type(session_id, key, config, warms + 1, full)


async def _judge(session_id: str, key: str, config: WarmConfig, record: Path,
                 now: float) -> tuple[tuple[str, ...], RecordFacts, int, WarmFacts | None]:
    """The reasons the tab is not warmed now (= empty: warm it), the facts of its record, its warms so far, and every
    fact the judgement read (None when the tab is gone)."""
    meta = sessions_meta.get(session_id)
    if meta is None:
        return (UNKNOWN_TAB,), RecordFacts(), 0, None
    _record, facts = await asyncio.to_thread(read_record, meta)
    warms, since = _warms(key, facts, now)
    full = await asyncio.to_thread(read_facts, meta, config, record, facts, warms=warms, minutes_since_typed=since,
                                   now=now)
    return (reasons(full) if is_due(full) else (NOT_DUE,)), facts, warms, full


async def _type(session_id: str, key: str, config: WarmConfig, count: int, facts: WarmFacts | None) -> bool:
    """Type the `count`-th warm into the tab, marked so its turn rings nothing. True when it was typed. `facts` are
    what the judgement read, for the log."""
    warm_mark.add(session_id)
    result = await pty_send(session_id, {"text": warm_envelope(count, config.times), "enter": True}, None)
    ok = bool(result.get("ok"))
    if ok:
        _typed[key] = (time.time(), count)
    else:
        warm_mark.remove(session_id)
    _last_reasons.pop(session_id, None)
    age = None if facts is None or facts.cache_age_minutes is None else round(facts.cache_age_minutes)
    pct = None if facts is None or facts.context_pct is None else round(facts.context_pct)
    logger.info("warm: sent session=%s n=%d of=%d cache_age_minutes=%s context_pct=%s ok=%s", session_id, count,
                config.times, age, pct, ok)
    return ok


def _log_held(session_id: str, key: str, held: tuple[str, ...], facts: RecordFacts, warms: int) -> None:
    if held == (NOT_DUE,):
        return
    ending = [reason for reason in held if reason in ENDING]
    if ending:
        if key not in _spent or _spent[key] != facts.last_answer_at:
            _spent[key] = facts.last_answer_at
            logger.info("warm: spent session=%s n=%d reason=%s", session_id, warms, ",".join(ending))
        return
    if _last_reasons.get(session_id) == held:
        return
    _last_reasons[session_id] = held
    logger.info("warm: not sent session=%s reasons=%s", session_id, ",".join(held))


async def note_answered(session_id: str, started_at: float | None = None) -> None:
    """Log what the warm's turn that just ended cost (= its answer's usage). Called from the `Stop` hook as a task."""
    meta = sessions_meta.get(session_id)
    if meta is None:
        return
    record, facts = await asyncio.to_thread(read_record, meta)
    usage = await asyncio.to_thread(last_answer_usage, record) if record is not None else None
    usage = usage or {}
    seconds = "" if started_at is None else f" seconds={time.time() - started_at:.0f}"
    logger.info("warm: answered session=%s n=%d cache_read=%s cache_write=%s input=%s output=%s%s%s", session_id,
                facts.warm_count, usage.get("cache_read_input_tokens"), usage.get("cache_creation_input_tokens"),
                usage.get("input_tokens"), usage.get("output_tokens"), seconds,
                " broke=1" if facts.warm_broken else "")
    if facts.warm_broken:
        logger.warning("warm: broke session=%s n=%d %s (no more warms in this conversation)", session_id,
                       facts.warm_count, facts.warm_broke_by)


def setting_problems() -> list[str]:
    """What is miswritten in the agents' `warm`, with the sleep's minutes of each place."""
    agents = _config.AGENTS
    sleep_of: dict[str, int | None] = {}
    for agent_id, agent in (agents.items() if isinstance(agents, dict) else ()):
        if not isinstance(agent, dict):
            continue
        sleep_of[f"agents.{agent_id}"] = _minutes(agent.get("sleep"))
        tiers = agent.get("tiers") if isinstance(agent.get("tiers"), dict) else {}
        for tier, section in tiers.items():
            if isinstance(section, dict):
                sleep_of[f"agents.{agent_id}.tiers.{tier}"] = _minutes(section.get("sleep", agent.get("sleep")))
    return warm_settings.problems(agents, sleep_of)


def _minutes(sleep: object) -> int | None:
    minutes = sleep.get("minutes") if isinstance(sleep, dict) else None
    return minutes if isinstance(minutes, int) and not isinstance(minutes, bool) and minutes >= 1 else None


async def warm_loop(interval_sec: float = TICK_SEC) -> None:
    """Name what is miswritten in the settings once, then look over the tabs every `interval_sec`."""
    for problem in setting_problems():
        logger.warning("warm: setting %s", problem)
    logger.info("warm_loop started (interval=%ds)", interval_sec)
    try:
        while True:
            await asyncio.sleep(interval_sec)
            try:
                await tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("warm_loop iteration failed")
    except asyncio.CancelledError:
        logger.info("warm_loop cancelled")
        raise
