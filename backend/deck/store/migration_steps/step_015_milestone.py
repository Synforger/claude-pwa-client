"""Step 15 of the tables: the milestone, a day by which something is to be done, on an axis of its own. A milestone is a row (`items`, level `milestone`, with no parent: its
day is `due`, its condition `done_condition`, the tier that holds it `owner`) and a project is tied to it by a line (`links`, kind `milestone`, from the project to the milestone),
a project to any number of milestones. The columns are the ones the rows and lines already have, so the step changes no table: it is taken so that a file that holds
milestones is marked as such, and a client from before it (which would read a level it does not know) refuses the file instead of reading it wrongly (`UnsupportedVersion`).
The one index is the lookup of the lines of a kind, which the screens ask for by milestone. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
CREATE INDEX IF NOT EXISTS links_by_kind ON links (kind, other_id);
"""

STEP = Migration(version=15, name="milestone", script=SCRIPT)
