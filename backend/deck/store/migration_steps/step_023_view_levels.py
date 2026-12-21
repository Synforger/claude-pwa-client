"""Step 23 of the tables: two more things a saved view keeps, which kinds of row a tree and a gantt open at first (`open_levels`, JSON text: goal, project and task, each true or
false) and whether the kanban draws requests as cards (`requests_as_cards`). A view saved before this keeps the first values the screen opens with. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE views ADD COLUMN open_levels TEXT NOT NULL DEFAULT '{"goal": true, "project": true, "task": false}';
ALTER TABLE views ADD COLUMN requests_as_cards INTEGER NOT NULL DEFAULT 0;
"""

STEP = Migration(version=23, name="view_levels", script=SCRIPT)
