"""Step 2 of the tables: the notices that are owed to a tab and not yet delivered (`pending_notices`). A write that ends a wait
or answers a question of the operator's names the tab to tell; the mouth that took the write keeps the line here first and
marks it delivered after the message reached the tab, so a tab that is asleep, closed or restarting is told when it can
be (at the start of the backend and by a patrol). A line is never removed: it ends delivered or given up. Listed in
`store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
CREATE TABLE pending_notices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    to_party TEXT NOT NULL,
    item_id INTEGER NOT NULL REFERENCES items(id),
    detail TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_attempt_at TEXT,
    delivered_at TEXT,
    gave_up_at TEXT
);
CREATE INDEX pending_notices_open ON pending_notices(delivered_at, gave_up_at);
"""

STEP = Migration(version=2, name="pending_notices", script=SCRIPT)
