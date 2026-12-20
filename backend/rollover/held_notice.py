"""Tells a conversation once why it is not asked to close: it is past its working line (`context`) while its tools
run commands in the background, which the end of the conversation would stop (`held_envelope.py`).

The notice is typed only into a running claude, the way the ask to close is (`pty_send`), and only when typing it
changes nothing else: not into a conversation that ends in a usage-limit stop or still owes the continuation of one
(a typed prompt counts as the operator's and would settle it), and not while the account hold or the account fallback
has asked the tab to stop or to carry on, and not while a record the watch reads cannot be read (a shell it counts may
then be that of a foreground call, `UNREAD`). Such a tab is looked at again on the next look.

One notice per conversation (= its record). What was told is kept in memory and, for a record not seen yet (after a
restart of the backend), read from the record itself. A notice typed counts as told even when it did not reach the
record, so it is never typed on every look.

`told_in`, `blocker` and `type_once` are shared with the notice ahead of the line (`ahead_notice.py`).

Used by `rollover.py`.
"""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from backend._common.state import sessions_meta
from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING, unwrap_pasted
from backend.rollover.held_envelope import TAG, held_envelope
from backend.rollover.tool_shells import ToolShell
from backend.routes.agent_messages import entered_text
from backend.terminal.pty_discover import claude_in_pane
from backend.terminal.routes import pty_send

logger = logging.getLogger(__name__)

LIMIT = "limit"
ACCOUNT = "account"
NO_CLAUDE = "no_claude"
UNREAD = "unread"

_MARK = f"<{TAG} ".encode()

# Per record: whether the conversation was told (= read from the record the first time it is seen).
_told: dict[str, bool] = {}
# Per record: the reason the last notice was put off (= the log says so when it changes).
_deferred: dict[str, str] = {}


def told_in(record: Path, mark: bytes = _MARK, head: str = CLIENT_NOTICE_OPENING) -> bool:
    """Whether the record holds a notice the client typed (= typed, or queued while the conversation worked): a row
    that holds `mark` and whose text begins with `head`. Blocking."""
    try:
        with record.open("rb") as fh:
            for raw in fh:
                if mark not in raw:
                    continue
                try:
                    row = json.loads(raw)
                except ValueError:
                    continue
                text = entered_text(row) if isinstance(row, dict) else None
                if text and unwrap_pasted(text).lstrip().startswith(head):
                    return True
    except OSError:
        return False
    return False


def blocker(session_id: str, record: Path) -> str | None:
    """Why a notice may not be typed into the tab now (`LIMIT`, `ACCOUNT`), None when it may. Blocking."""
    # Imported here: the sleep package reads the rollover watch, which imports this module.
    from backend.sleep.sleep_sensors import record_facts_of  # noqa: PLC0415
    meta = sessions_meta.get(session_id)
    if meta is not None and (meta.pause_asked_at or meta.hold_asked_at or meta.owes_carry_on):
        return ACCOUNT
    try:
        facts = record_facts_of(record)
    except OSError:
        return LIMIT
    if facts.limit_stop is not None or facts.continuation_owed is not None:
        return LIMIT
    return None


def was_told(key: str, record: Path) -> bool:
    """Whether the conversation of `record` was told already. Blocking on the first look at a record."""
    if key not in _told:
        _told[key] = told_in(record)
    return _told[key]


def _log_deferred(session_id: str, key: str, reason: str, deferred: dict[str, str]) -> None:
    if deferred.get(key) == reason:
        return
    deferred[key] = reason
    logger.info("rollover: notice deferred session=%s reason=%s", session_id, reason)


async def type_once(session_id: str, key: str, text: str, why_not: str | None, told: dict[str, bool],
                    deferred: dict[str, str]) -> dict | None:
    """Type a notice into the tab and mark `key` in `told`, unless `why_not` (from `blocker`) or a claude that is gone
    puts it off (kept in `deferred`). → what the typing answered, None when it was put off."""
    if why_not is None and not await asyncio.to_thread(claude_in_pane, session_id):
        why_not = NO_CLAUDE
    if why_not is not None:
        _log_deferred(session_id, key, why_not, deferred)
        return None
    told[key] = True
    deferred.pop(key, None)
    result = await pty_send(session_id, {"text": text, "enter": True}, None)
    if result.get("reason") == "window_open":
        told.pop(key, None)    # a window open on the tab refused it: nothing was typed, so it is told again later
    return result


async def tell(session_id: str, key: str, reason: str, context_pct: int | None, line_pct: float | None,
               shells: list[ToolShell], why_not: str | None) -> None:
    """Type the notice into the tab, unless `why_not` (from `blocker`) or a claude that is gone puts it off."""
    result = await type_once(session_id, key, held_envelope(reason, context_pct, line_pct, shells), why_not,
                             _told, _deferred)
    if result is None:
        return
    logger.info("rollover: told held session=%s context_pct=%s background=%s ok=%s", session_id, context_pct,
                ",".join(str(shell.pid) for shell in shells), result.get("ok"))


def forget(records: set[str]) -> None:
    """Drop what is kept for records that are gone."""
    for table in (_told, _deferred):
        for key in [k for k in table if k not in records]:
            del table[key]
