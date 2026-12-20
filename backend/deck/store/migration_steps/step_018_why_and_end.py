"""Step 18 of the tables: the two columns of `items` that say why a row is made, `origin` (where the row came from: a link to the conversation the operator
said it in, or the address of a meeting or thread) and `for_whom` (who receives what the row makes). A row made before the step holds them empty. Listed in
`store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN origin TEXT;
ALTER TABLE items ADD COLUMN for_whom TEXT;
"""

STEP = Migration(version=18, name="why_and_end", script=SCRIPT)
