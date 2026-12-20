"""Step 14 of the tables: the column `question_due` of `items`, the day by which the operator is asked to answer the question a task waits on
(`tabs deck ask --due`). It is the question's own day, so the task's `due` is not moved by asking. `tabs deck ask` writes it and the answer
empties it (no other write sets it); a row made before the step has none. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN question_due TEXT;
"""

STEP = Migration(version=14, name="question_due", script=SCRIPT)
