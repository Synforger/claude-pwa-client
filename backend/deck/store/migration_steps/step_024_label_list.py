"""Step 24 of the tables: the labels become a list a book keeps (`labels`: the name, what it gathers, who put it on the list and when), and a row ties a label by its
name (`item_labels`: the row and the name), so a name a row holds stays on the row when it is not on the list. The labels the rows held before this step are put on
the list, put there by `deck` at the time of the step with no note. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
CREATE TABLE labels_listed (
    name TEXT PRIMARY KEY,
    note TEXT,
    added_by TEXT,
    added_at TEXT
);
INSERT INTO labels_listed (name, note, added_by, added_at)
    SELECT name, NULL, 'deck', strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now') FROM labels;

CREATE TABLE item_labels_named (
    item_id INTEGER NOT NULL REFERENCES items(id),
    name TEXT NOT NULL,
    PRIMARY KEY (item_id, name)
);
INSERT INTO item_labels_named (item_id, name)
    SELECT item_labels.item_id, labels.name FROM item_labels JOIN labels ON labels.id = item_labels.label_id;

DROP TABLE item_labels;
DROP TABLE labels;
ALTER TABLE labels_listed RENAME TO labels;
ALTER TABLE item_labels_named RENAME TO item_labels;
"""

STEP = Migration(version=24, name="label_list", script=SCRIPT)
