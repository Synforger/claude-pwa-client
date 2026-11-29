"""Reads the facts a tab's warm is judged on (`warm_judgement.WarmFacts`): the break as the sleep reads it, the
conversation record, the context, the account, the machine's memory, the voice screen, the input box and the
messages that wait for the tab. Blocking (records, the process table, the terminal): the patrol runs it in a thread.

Used by the warm patrol (`warm_patrol.py`).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend._common.state import SessionDef, is_voice_open
from backend.account_fallback import fallback_settings
from backend.account_hold import hold_settings
from backend.account_hold.hold_tabs import account_of
from backend.cache_warm.warm_judgement import WarmFacts, account_is_clear
from backend.cache_warm.warm_settings import WarmConfig
from backend.jsonl.jsonl_tail import rows_backward
from backend.rollover import rollover
from backend.sleep import sleep_patrol, sleeper
from backend.sleep.record_facts import RecordFacts
from backend.sleep.sleep_judgement import judge
from backend.sleep.sleep_sensors import gather, record_facts_of
from backend.sleep.sleep_settings import sleep_minutes
from backend.terminal import first_message
from backend.terminal.runner import read_input_box
from backend.terminal.session_resolver import resolve_agent_cfg
from backend.tickets import answer_delivery
from backend.usage.usage import read_all_rate_limits_tail

# How far back from its end a record is read for the usage of its last answer (= a warm's turn is a few rows).
USAGE_ROWS_MAX = 50


def read_record(meta: SessionDef) -> tuple[Path | None, RecordFacts]:
    """The tab's conversation record and its facts (empty when it has none or it cannot be read)."""
    record = jsonl_watcher.get_jsonl_for(meta.id)
    try:
        return record, record_facts_of(record) if record is not None else RecordFacts()
    except OSError:
        return record, RecordFacts()


def read_facts(meta: SessionDef, config: WarmConfig, record: Path | None, facts: RecordFacts, *, warms: int,
               minutes_since_typed: float | None, now: float | None = None) -> WarmFacts:
    """Every fact the warm of `meta`'s tab is judged on. `warms` and `minutes_since_typed` are the patrol's (= they
    count the warms typed that the record does not show yet)."""
    now = time.time() if now is None else now
    session_id = meta.id
    sleep = gather(session_id, 0, read_all=True)
    current = account_of(meta)
    home = meta.fallback_from or current
    working = rollover.settings_for(session_id) or {}
    working_line = (working.get("working") or {}).get("context_pct") if isinstance(working.get("working"), dict) else None
    return WarmFacts(
        config=config,
        is_child=meta.child,
        is_ask_tab=(resolve_agent_cfg(session_id) or {}).get("ask") is True,
        sleep_minutes=sleep_minutes(session_id),
        asleep=meta.sleep is not None or sleeper.is_falling_asleep(session_id) or sleep.claude_running is False,
        break_reasons=judge(sleep, 0),
        answered_since_wake=sleep.answered_since_start,
        close_asks=sleep.rollover_asks if sleep.rollover_asks is not None else (
            rollover.close_requests(record) if record is not None else 0),
        record=facts,
        warms=warms,
        cache_age_minutes=None if facts.last_answer_at is None else (now - facts.last_answer_at) / 60,
        minutes_since_typed=minutes_since_typed,
        context_pct=sleep.context_pct,
        working_line_pct=working_line if isinstance(working_line, (int, float)) else None,
        account_clear=current is not None and account_is_clear(
            read_all_rate_limits_tail(), current, hold_settings.read_rules().get(current),
            fallback_settings.read_rules().get(home) if home is not None else None, now),
        pinned=meta.account_pinned,
        moved=meta.fallback_from is not None and current != meta.fallback_from,
        short_of_memory=sleep_patrol.machine_is_short_of_memory(),
        voice_open=is_voice_open(session_id),
        input_box=read_input_box(session_id),
        mail_waiting=bool(meta.kept_messages) or first_message.holds_messages(session_id)
        or answer_delivery.waits_for(session_id),
    )


def last_answer_usage(record: Path) -> dict | None:
    """The usage of the newest answer of the record (= the warm's own answer, read after its turn ended)."""
    for count, (text, _start, _end) in enumerate(rows_backward(record)):
        if count >= USAGE_ROWS_MAX:
            break
        try:
            row = json.loads(text)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("type") == "assistant" and not row.get("isSidechain"):
            usage = (row.get("message") or {}).get("usage")
            if isinstance(usage, dict) and usage:
                return usage
    return None
