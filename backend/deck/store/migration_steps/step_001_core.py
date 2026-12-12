"""Step 1 of the tables: the rows (`items`, the four levels in one set of columns; what a level must fill is judged by
`rules/`, not here), their lines (`links`), labels, and the record (`events`), which a trigger keeps from being changed or
removed. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
CREATE TABLE items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level TEXT NOT NULL,
    parent_id INTEGER REFERENCES items(id),
    title TEXT NOT NULL,
    description TEXT,
    purpose TEXT,
    owner TEXT,
    assignee TEXT,
    counterpart_tab TEXT,
    waiting_on TEXT,
    wait_condition TEXT,
    deliverable TEXT,
    done_condition TEXT,
    done_evidence TEXT,
    state TEXT NOT NULL,
    cancel_reason TEXT,
    start_planned TEXT,
    start_actual TEXT,
    due TEXT,
    deadline TEXT,
    deadline_with TEXT,
    health TEXT,
    position INTEGER NOT NULL DEFAULT 0,
    estimate_head_usd REAL,
    estimate_children_usd REAL,
    estimate_hours REAL,
    actual_head_usd REAL,
    actual_children_usd REAL,
    actual_hours REAL,
    needs_human INTEGER NOT NULL DEFAULT 0,
    conclusion TEXT,
    recommendation TEXT,
    candidates TEXT NOT NULL DEFAULT '[]',
    answer TEXT,
    permanent_key TEXT UNIQUE,
    source_name TEXT,
    source_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX items_parent ON items(parent_id, position);
CREATE INDEX items_assignee ON items(assignee, state);
CREATE UNIQUE INDEX items_source ON items(source_name, source_id) WHERE source_name IS NOT NULL;

CREATE TABLE links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    item_id INTEGER NOT NULL REFERENCES items(id),
    other_id INTEGER REFERENCES items(id),
    external_db TEXT,
    created_at TEXT NOT NULL,
    CHECK ((other_id IS NULL) <> (external_db IS NULL))
);
CREATE INDEX links_item ON links(item_id);
CREATE INDEX links_other ON links(other_id);

CREATE TABLE labels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE item_labels (
    item_id INTEGER NOT NULL REFERENCES items(id),
    label_id INTEGER NOT NULL REFERENCES labels(id),
    PRIMARY KEY (item_id, label_id)
);

CREATE TABLE events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES items(id),
    at TEXT NOT NULL,
    writer_kind TEXT NOT NULL,
    writer_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    payload TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX events_item ON events(item_id, id);
CREATE TRIGGER events_never_changed BEFORE UPDATE ON events
BEGIN SELECT RAISE(ABORT, 'events are only added'); END;
CREATE TRIGGER events_never_removed BEFORE DELETE ON events
BEGIN SELECT RAISE(ABORT, 'events are only added'); END;
"""

STEP = Migration(version=1, name="core", script=SCRIPT)
