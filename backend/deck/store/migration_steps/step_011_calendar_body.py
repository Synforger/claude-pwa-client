"""Step 11 of the tables: what an event of a calendar holds besides its title and time. `calendar_entries` gains `location`, `description`
(plain text), `guests` and `attachments` (JSON lists), `html_link` (the address of the event in the calendar's own page), `organizer_name`
and `organizer_email`, and `meeting_url` (the address that joins its video meeting); `calendar_syncs` gains `name`, the name the calendar
goes by. An entry only Deck has never has them. The sync tokens kept so far are cleared, so that the next read of every calendar is a full
one and fills these columns of the entries that are already kept (a read by token gives only what changed, so it would leave them empty
until each event changed). Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
ALTER TABLE calendar_entries ADD COLUMN location TEXT;
ALTER TABLE calendar_entries ADD COLUMN description TEXT;
ALTER TABLE calendar_entries ADD COLUMN guests TEXT;
ALTER TABLE calendar_entries ADD COLUMN html_link TEXT;
ALTER TABLE calendar_entries ADD COLUMN organizer_name TEXT;
ALTER TABLE calendar_entries ADD COLUMN organizer_email TEXT;
ALTER TABLE calendar_entries ADD COLUMN meeting_url TEXT;
ALTER TABLE calendar_entries ADD COLUMN attachments TEXT;
ALTER TABLE calendar_syncs ADD COLUMN name TEXT;
UPDATE calendar_syncs SET sync_token = NULL;
"""

STEP = Migration(version=11, name="calendar_body", script=SCRIPT)
