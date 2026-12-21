"""Step 22 of the tables: the table `views`, one row for each page of the screen that keeps how its rows are shown (the kind of view, the filters, the sort, the
grouping, the columns left out, how a done row is shown and which kinds of row are shown). `page_key` is `book:<book>` for the page of a book and
`item:<book>:<row id>` for the page of a theme, a project or a milestone; `filters`, `sort` and `hidden_columns` are JSON text. Nothing reads or writes it any more (the named views of a machine are `store/view_presets.py`); the table stays
because a step cannot be taken back. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

from backend.deck.store.migrations import Migration

SCRIPT = """
CREATE TABLE views (
    page_key TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    filters TEXT NOT NULL,
    sort TEXT NOT NULL,
    group_by TEXT,
    hidden_columns TEXT NOT NULL,
    closed_mode TEXT NOT NULL,
    show_requests INTEGER NOT NULL,
    show_provisional INTEGER NOT NULL,
    show_cancelled INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);
"""

STEP = Migration(version=22, name="views", script=SCRIPT)
