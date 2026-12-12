"""Step 2 of the tables: the entries of the calendars (`calendar_entries`; an event Google gives, or one only Deck has), the
sync state of each calendar (`calendar_syncs`: its token and when it was read) and the one row that says when the book last
tried to read them (`calendar_book_sync`). Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
CREATE TABLE calendar_entries (
    calendar_id TEXT NOT NULL,
    entry_id TEXT NOT NULL,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    ends_at TEXT NOT NULL,
    all_day INTEGER NOT NULL,
    recurring_event_id TEXT,
    external_updated_at TEXT,
    deck_only INTEGER NOT NULL DEFAULT 0,
    span_start INTEGER NOT NULL,
    span_end INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (calendar_id, entry_id)
);
CREATE INDEX calendar_entries_span ON calendar_entries(span_start, span_end);

CREATE TABLE calendar_syncs (
    calendar_id TEXT PRIMARY KEY,
    color TEXT,
    sync_token TEXT,
    full_synced_at TEXT,
    synced_at TEXT,
    failed_reason TEXT
);

CREATE TABLE calendar_book_sync (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    tried_at TEXT,
    synced_at TEXT
);
"""

STEP = Migration(version=2, name="calendar", script=SCRIPT)
