"""The files the tests of `backend/deck/` share: an empty notebook and the sample, both in memory with a clock that ticks."""
from __future__ import annotations

from typing import Iterator

import pytest

from backend.deck.sample.sample_deck import SampleRows, open_sample
from backend.deck.sample.ticking_clock import TickingClock
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase


@pytest.fixture
def database() -> Iterator[DeckDatabase]:
    with DeckDatabase.open(MEMORY_PATH, clock=TickingClock()) as opened:
        yield opened


@pytest.fixture
def sample() -> Iterator[tuple[DeckDatabase, SampleRows]]:
    opened, rows = open_sample()
    try:
        yield opened, rows
    finally:
        opened.close()
