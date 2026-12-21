"""Step 19 of the tables: the two columns of `items` that say how a row stands and what its day is tied to, `next_check` (the day a waiting row is looked at next, a
text day) and `due_follows` (what a due day was fitted to: `deadline:<row>`, `event:<id of an event>`, `after:<row>` or `operator`; a row with none holds a due day that
is only an estimate). A row made before the step holds them empty. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN next_check TEXT;
ALTER TABLE items ADD COLUMN due_follows TEXT;
"""

STEP = Migration(version=19, name="status_and_dates", script=SCRIPT)
