"""Step 17 of the tables: what a question is asked with besides its recommendation and conclusion, three columns of `items` (`since_last`, `now_state` and
`outcomes`, the last a list of sentences kept as JSON like `candidates`) and the same words about a proposal, three columns of `proposals` (`since_last`, `now_state`
and `if_passed`). A question or a proposal made before the step holds them empty. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN since_last TEXT;
ALTER TABLE items ADD COLUMN now_state TEXT;
ALTER TABLE items ADD COLUMN outcomes TEXT NOT NULL DEFAULT '[]';
ALTER TABLE proposals ADD COLUMN since_last TEXT NOT NULL DEFAULT '';
ALTER TABLE proposals ADD COLUMN now_state TEXT NOT NULL DEFAULT '';
ALTER TABLE proposals ADD COLUMN if_passed TEXT NOT NULL DEFAULT '';
"""

STEP = Migration(version=17, name="question_form", script=SCRIPT)
