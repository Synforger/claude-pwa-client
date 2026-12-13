"""Step 6 of the tables: the proposals a tab puts forward for the operator to decide (`proposals`) and what each holds
(`proposal_entries`). A proposal is one bundle of one tab's, with its reason and the time it was made; an entry is a row the tab
put forward as provisional (`add`) or a change to a row that is already there which is not written until the operator confirms it
(`change`, its fields as JSON). A row already provisional, made by a tab, is put into the bundle of that tab and day. Listed in
`store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
CREATE TABLE proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    tab TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE (tab, name)
);
CREATE TABLE proposal_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id INTEGER NOT NULL REFERENCES proposals(id),
    kind TEXT NOT NULL,
    item_id INTEGER NOT NULL REFERENCES items(id),
    changes TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    settled_at TEXT,
    UNIQUE (proposal_id, kind, item_id)
);
CREATE INDEX proposal_entries_item ON proposal_entries(item_id);

INSERT INTO proposals (name, tab, reason, created_at)
SELECT date(items.created_at, 'localtime'), events.writer_id, '', MIN(items.created_at)
FROM items JOIN events ON events.item_id = items.id AND events.kind = 'created' AND events.writer_kind = 'tab'
WHERE items.state = 'provisional' AND items.hidden_at IS NULL
GROUP BY date(items.created_at, 'localtime'), events.writer_id;

INSERT INTO proposal_entries (proposal_id, kind, item_id, changes, created_at)
SELECT proposals.id, 'add', items.id, '{}', items.created_at
FROM items JOIN events ON events.item_id = items.id AND events.kind = 'created' AND events.writer_kind = 'tab'
JOIN proposals ON proposals.tab = events.writer_id AND proposals.name = date(items.created_at, 'localtime')
WHERE items.state = 'provisional' AND items.hidden_at IS NULL;
"""

STEP = Migration(version=7, name="proposals", script=SCRIPT)
