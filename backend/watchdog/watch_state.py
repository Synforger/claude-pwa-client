"""What the watchdog keeps from one run to the next. Held by watch_judgement, state_store and watch_run."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WatchState:
    """`stalled_since`: when the backend first did not answer in the present stretch, `kicked_at`: when it was last woken.

    Both are seconds since the epoch, and `None` when there is nothing to remember."""

    stalled_since: float | None = None
    kicked_at: float | None = None

    @property
    def is_empty(self) -> bool:
        return self.stalled_since is None and self.kicked_at is None
