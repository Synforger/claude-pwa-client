"""Step 6 of the tables: the column `hidden_at` of `items`, the time a row was taken out of every read (a stray standing row, see
`doors/stray_standing.py`). The row stays in the file with its record, since the events of a row are only added and are never
removed; `store/item_rows.py` leaves it out of what it lists. A row made before the step is not hidden. Listed in
`store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN hidden_at TEXT;
"""

STEP = Migration(version=6, name="hidden", script=SCRIPT)
