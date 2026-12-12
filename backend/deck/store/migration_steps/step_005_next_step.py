"""Step 5 of the tables: the column `next_step` of `items`, the one sentence that says what is done next on a task. The owner of the
row writes it and rewrites it as the work moves; a row made before the step has none. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN next_step TEXT;
"""

STEP = Migration(version=5, name="next_step", script=SCRIPT)
