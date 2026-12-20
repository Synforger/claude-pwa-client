"""Step 9 of the tables: the column `hidden_by_tier` of `items`, the id of the tier whose closing hid the row (`doors/tier_close.py`).
It rides on `hidden_at` (step 6): a row closed with its tier holds both, and opening the tier again clears the rows that name it
and no other. A row hidden for any other reason (a stray standing row) holds `hidden_at` alone, so a reopening never brings it back.
A row made before the step names no tier. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN hidden_by_tier TEXT;
"""

STEP = Migration(version=9, name="tier_close", script=SCRIPT)
