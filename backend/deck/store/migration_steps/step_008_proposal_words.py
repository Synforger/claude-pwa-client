"""Step 8 of the tables: what a proposal says about itself, beyond its reason: `summary` (the one sentence that says what it does),
`context` (the gist of the conversation it came out of) and `tier` (the id of the tier of the tab that put it forward, written by the
backend when the bundle is made). A proposal made before this step holds all three empty. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE proposals ADD COLUMN summary TEXT NOT NULL DEFAULT '';
ALTER TABLE proposals ADD COLUMN context TEXT NOT NULL DEFAULT '';
ALTER TABLE proposals ADD COLUMN tier TEXT NOT NULL DEFAULT '';
"""

STEP = Migration(version=8, name="proposal_words", script=SCRIPT)
