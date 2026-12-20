"""A clock for the sample and the tests: it starts at a fixed moment and has passed one more minute each time it is read, so
the lines of a record come in a fixed order and no test waits for time. Used by `sample/sample_deck.py` and the tests.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

SAMPLE_START = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


class TickingClock:
    def __init__(self, start: datetime = SAMPLE_START) -> None:
        self._start = start
        self._minutes = 0

    def __call__(self) -> datetime:
        self._minutes += 1
        return self._start + timedelta(minutes=self._minutes)
