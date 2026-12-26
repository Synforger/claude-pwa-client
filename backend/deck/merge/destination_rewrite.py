"""The ids of agents in the rows the book moved into already holds, written as they are now: the head of every tier id in the columns that hold one, and the standing
keys the plan decided (`plan_items.py`). The lines of its record are not touched: they are only ever added. Reads and writes the tables only. Used by `merge_run.py` (counting
for a `dry` run) and `merge_write.py`.
"""
from __future__ import annotations

import sqlite3
from typing import Mapping

from backend.deck.merge.party_words import SEPARATOR

#: The columns of the tables of a book that hold a tier id, or the id of the tab or the tier that asked or answered (a tab's id has no agent in it and is left as it is)
PARTY_COLUMNS = (("items", "owner"), ("items", "assignee"), ("items", "reviewer"), ("items", "counterpart_tab"), ("items", "hidden_by_tier"), ("proposals", "tier"), ("proposals", "tab"),
                 ("pending_notices", "to_party"), ("questions", "asked_by"), ("questions", "answered_by"), ("labels", "added_by"))


def count_rewrites(connection: sqlite3.Connection, agent_ids: Mapping[str, str], key_moves: Mapping[int, str]) -> dict[str, int]:
    """How many tier ids (and standing keys) of the book get written as they are now, by `<table>.<column>`."""
    counts: dict[str, int] = {}
    for table, column in PARTY_COLUMNS:
        found = sum(connection.execute(f"SELECT COUNT(*) FROM {table} WHERE substr({column}, 1, ?) = ?", (len(f"{old}{SEPARATOR}"), f"{old}{SEPARATOR}")).fetchone()[0]
                    for old in agent_ids)
        if found:
            counts[f"{table}.{column}"] = found
    if key_moves:
        counts["items.permanent_key"] = len(key_moves)
    return counts


def rewrite_parties(connection: sqlite3.Connection, agent_ids: Mapping[str, str], key_moves: Mapping[int, str]) -> None:
    """Write the id of each agent as it is now at the head of every tier id of the book, and the standing keys of `key_moves`."""
    for table, column in PARTY_COLUMNS:
        for old, new in agent_ids.items():
            head = f"{old}{SEPARATOR}"
            connection.execute(f"UPDATE {table} SET {column} = ? || substr({column}, ?) WHERE substr({column}, 1, ?) = ?", (f"{new}{SEPARATOR}", len(head) + 1, len(head), head))
    for item_id, key in key_moves.items():
        connection.execute("UPDATE items SET permanent_key = ? WHERE id = ?", (key, item_id))
