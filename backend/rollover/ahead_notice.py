"""Tells a conversation once that it reached its notice line (`working.notice_pct`), ahead of the line it is asked to
close at (`ahead_envelope.py`). It is typed under the same conditions as the notice of a held rollover and, like it,
counts once per conversation (= its record), read from the record after a restart of the backend (`held_notice.py`).

Used by `rollover.py`.
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from backend.rollover import held_notice
from backend.rollover.ahead_envelope import HEAD, ahead_envelope
from backend.routes.rollover import TAG

logger = logging.getLogger(__name__)

# Per record: whether the conversation was told (= read from the record the first time it is seen).
_told: dict[str, bool] = {}
# Per record: the reason the last notice was put off (= the log says so when it changes).
_deferred: dict[str, str] = {}


async def tell(session_id: str, key: str, context_pct: int, line_pct: float) -> None:
    """Type the notice into the tab, unless the conversation of `key` was told or the tab may not be typed into now."""
    record = Path(key)
    if key not in _told:
        _told[key] = await asyncio.to_thread(held_notice.told_in, record, f"<{TAG} ".encode(), HEAD)
    if _told[key]:
        return
    why_not = await asyncio.to_thread(held_notice.blocker, session_id, record)
    result = await held_notice.type_once(session_id, key, ahead_envelope(context_pct, line_pct), why_not,
                                         _told, _deferred)
    if result is not None:
        logger.info("rollover: noticed session=%s context_pct=%s line=%g ok=%s", session_id, context_pct, line_pct,
                    result.get("ok"))


def forget(records: set[str]) -> None:
    """Drop what is kept for records that are gone."""
    for table in (_told, _deferred):
        for key in [k for k in table if k not in records]:
            del table[key]
