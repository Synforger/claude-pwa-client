"""Step 12 of the tables: the column `work_path` of `items`, where the row keeps its writing (its `log.md`): a path from the folder of the
agent that holds the row, such as `tiers/AP/tiers/Deck/work/245-c1-c2/`. `tabs deck work` writes it (it is not a field a write may set); a row
made before the step has none. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN work_path TEXT;
"""

STEP = Migration(version=12, name="work_path", script=SCRIPT)
