"""Step 20 of the tables: the column of `items` that holds the overview of a theme, `overview` (what there is under the theme and what it was put up to aim at). A row made
before the step holds it empty. Step 21 (the table of questions) is another piece of work's, so the list jumps from 20 to 22. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN overview TEXT;
"""

STEP = Migration(version=20, name="overview", script=SCRIPT)
