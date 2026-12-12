"""The least time between two hands of one kind to one window: a hand that comes sooner is dropped and counted. Asked by
`tell_window.py` for the hands whose row sets `min_gap_sec`.

In memory only, like the table of windows.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

logger = logging.getLogger(__name__)

#: A row not touched for this long is forgotten, so that windows that closed leave nothing behind.
FORGET_AFTER_SEC = 600.0


@dataclass
class _Last:
    at: float
    dropped: int = 0


_last: dict[tuple[str, str], _Last] = {}


def allow(window: str, kind: str, min_gap_sec: float) -> bool:
    """Whether a hand of `kind` may go to `window` now. False when the last one that went was less than `min_gap_sec`
    ago; that hand is counted, and the count is written to the log when the next one goes."""
    now = time.monotonic()
    _forget_old(now)
    found = _last.get((window, kind))
    if found is not None and now - found.at < min_gap_sec:
        found.dropped += 1
        return False
    if found is not None and found.dropped:
        logger.info("ide: %d %s hand(s) to window %s were dropped for coming within %.1f s of the one before",
                    found.dropped, kind, window, min_gap_sec)
    _last[(window, kind)] = _Last(at=now)
    return True


def dropped_count(window: str, kind: str) -> int:
    """How many hands of `kind` to `window` were dropped since the last one that went."""
    found = _last.get((window, kind))
    return 0 if found is None else found.dropped


def _forget_old(now: float) -> None:
    for key in [key for key, row in _last.items() if now - row.at > FORGET_AFTER_SEC]:
        del _last[key]
