"""Step 16 of the tables: the column `done_check` of `items`, the one line (`<kind> <arguments>`) that says how the machine sees a request made for the operator
is done (`rules/done_check_rules.py`). The backend of the machine that holds the book looks at it every ten minutes and closes the row when it holds
(`service/check_service.py`). A row made before the step has none. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE items ADD COLUMN done_check TEXT;
"""

STEP = Migration(version=16, name="done_check", script=SCRIPT)
