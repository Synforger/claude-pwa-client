"""Takes the sleep mark off a tab whose claude runs again, and says which conversation it opened.

Two callers take the mark off, and whichever finds it first does: the SessionStart hook of the claude that just started
(`routes/hooks.py`, the moment the tab is awake) and the sleep patrol's look (`sleep_patrol.py`, which catches a hook
that did not come). Only the one that took the mark off saves, tells the screen and writes the log line.
"""
from __future__ import annotations

import asyncio
import logging

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend._common.state import SessionDef, save_sessions_meta, sessions_overview
from backend.accounts.tab_claim import claimed
from backend.sleep.sleeper import is_falling_asleep
from backend.terminal.pty_discover import claude_pid_in_pane

logger = logging.getLogger(__name__)


async def clear_when_awake(meta: SessionDef, *, bound_claude_sid: str | None = None) -> bool:
    """Take the sleep mark off the tab if a claude runs in its pane. `bound_claude_sid` is the conversation the claude
    opened when the caller knows it (the hook); else it is read from the tab's record. True when this call took the
    mark off; False leaves the tab as it was: no mark, the tab is falling asleep (its claude is ending, the mark is
    wanted), no claude in the pane, or another feature holds the tab."""
    session_id = meta.id
    if meta.sleep is None or is_falling_asleep(session_id):
        return False
    if await asyncio.to_thread(claude_pid_in_pane, session_id) is None:
        return False
    with claimed(session_id) as mine:
        if not mine:
            return False
        # The mark is read again after the last await: the other caller may have taken it off, or a sleep may have
        # started, while the pane was looked at.
        mark = meta.sleep
        if mark is None or is_falling_asleep(session_id):
            return False
        meta.sleep = None
        save_sessions_meta()
    sessions_overview.notify()
    if bound_claude_sid is None:
        record = jsonl_watcher.get_jsonl_for(session_id)
        bound_claude_sid = record.stem if record is not None else None
    log = logger.info if bound_claude_sid == mark.claude_sid else logger.warning
    log("sleep: woke session=%s claude_sid=%s bound=%s", session_id, mark.claude_sid, bound_claude_sid)
    return True
