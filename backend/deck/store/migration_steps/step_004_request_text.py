"""Step 4 of the tables: the column `request_text` of `items`, the first words of a request kept as they were said. It is written
when a row is made and never changed after (`rules/edit_rules.py`); a row made before the step has none. Listed in
`store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN request_text TEXT;
"""

STEP = Migration(version=4, name="request_text", script=SCRIPT)
