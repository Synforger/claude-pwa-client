"""Step 11 of the tables: what an event of a calendar holds besides its title and time. `calendar_entries` gains `location`, `description`
(plain text), `guests` (a JSON list of `{name, email, response}`) and `html_link` (the address of the event in the calendar's own page);
`calendar_syncs` gains `name`, the name the calendar goes by. An entry kept before the step has none of them (NULL) until a read of its
calendar gives it again, and an entry only Deck has never has them. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE calendar_entries ADD COLUMN location TEXT;
ALTER TABLE calendar_entries ADD COLUMN description TEXT;
ALTER TABLE calendar_entries ADD COLUMN guests TEXT;
ALTER TABLE calendar_entries ADD COLUMN html_link TEXT;
ALTER TABLE calendar_syncs ADD COLUMN name TEXT;
"""

STEP = Migration(version=11, name="calendar_body", script=SCRIPT)
