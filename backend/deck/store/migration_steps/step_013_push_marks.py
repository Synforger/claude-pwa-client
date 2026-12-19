"""Step 13 of the tables: the marks of what the push to the operator's device has already told (`push_marks`). One line for each
row that was told as "your turn" or as done (and one line that says the book was first looked at), so that the same row is never sent
twice, also after the backend restarts. A line is never removed. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
CREATE TABLE push_marks (
    key TEXT PRIMARY KEY,
    sent_at TEXT NOT NULL
);
"""

STEP = Migration(version=13, name="push_marks", script=SCRIPT)
