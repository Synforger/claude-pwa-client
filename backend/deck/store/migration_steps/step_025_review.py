"""Step 25 of the tables: the three columns of `items` for a row that is looked at before it is done: `reviewer` (a tier's id or the operator), `review_note`
(what they are asked to look at) and `review_passed_at` (when they passed it). A row made before the step holds them empty. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN reviewer TEXT;
ALTER TABLE items ADD COLUMN review_note TEXT;
ALTER TABLE items ADD COLUMN review_passed_at TEXT;
"""

STEP = Migration(version=25, name="review", script=SCRIPT)
