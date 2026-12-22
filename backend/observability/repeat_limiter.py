"""Let the same key through once in a window of time, and remember a bounded number of keys.

Used by `operator_door.py` (one log line per door and User-Agent) and `operator_door_alert.py` (one push per door and
User-Agent), which keep a limiter each.
"""
from __future__ import annotations

import time
from collections.abc import Callable, Hashable

# The same key passes once in this time.
REPEAT_SEC = 600
# How many keys are remembered; the one let through longest ago is forgotten past this.
MAX_REMEMBERED_COUNT = 1000


class RepeatLimiter:
    """Says whether a key is due: true the first time, and again once `REPEAT_SEC` has passed since it was last true."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._passed_at: dict[Hashable, float] = {}

    def is_due(self, key: Hashable) -> bool:
        now = self._clock()
        passed_at = self._passed_at.get(key)
        if passed_at is not None and now - passed_at < REPEAT_SEC:
            return False
        # Put back at the end, so the first key is always the one let through longest ago.
        self._passed_at.pop(key, None)
        if len(self._passed_at) >= MAX_REMEMBERED_COUNT:
            del self._passed_at[next(iter(self._passed_at))]
        self._passed_at[key] = now
        return True
