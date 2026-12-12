"""Fills the notebook of the test backend with the sample notebook of Deck (`backend/deck/sample/sample_deck.py`), for the scenario of
the Deck screens (`scenarios/_golden/deck-views.spec.js`, through `helpers/deck-sample.js`).

    python load_deck_sample.py <notebook file>

A notebook that already has rows is left as it is (the scenario runs once for each browser project, and again on a retry), and
the file is written through the same mouths as a real write, so the backend that has it open reads the rows at its next look.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.sample.sample_deck import build_sample  # noqa: E402
from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import read_service  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402


def main(argv: list[str]) -> int:
    """Fill the notebook file named in `argv` when it is empty (see the module docstring)."""
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        if not read_service.list_items(database):
            build_sample(database)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
