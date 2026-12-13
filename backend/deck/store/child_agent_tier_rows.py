"""The reads and the writes that the rewriting of the old tier ids of a book needs (`doors/child_agent_tiers.py`). A tab that is
a child tab once wrote the id of its tier with the id of the child agent (`agent_sub:tiers/X`) where its parent's tab writes the id of
the parent (`agent_a:tiers/X`). Every column of the tables that holds the id of a tier is in `TIER_COLUMNS`; the others hold none (below).
A prefix is compared with `substr`, since the id of an agent may hold `_`, which `LIKE` reads as any character.
Used by `doors/child_agent_tiers.py`.

What holds a tier id and what does not (the tables of `migration_steps/`):
- `items.owner`, `items.assignee`, `proposals.tier`: tier ids, rewritten. A standing row (one with a `permanent_key`) is left, since its key
  is made from the name of its tier and a tier that has its own standing rows would get a second set.
- `items.counterpart_tab`, `proposals.tab`: the id of a tab. `items.waiting_on`, `items.source_id`: the words of a person or a ticket.
- `pending_notices.to_party`: a tab's id or a tier id; left, since a notice that is still owed would be delivered to another tab, late.
- `events.writer_id`, `events.payload`: the record, which a trigger keeps from being changed. `proposal_entries.changes`: only the fields
  of `CHANGE_FIELDS`, none of them a tier id.
"""
from __future__ import annotations

from backend.deck.store.deck_database import DeckDatabase

#: The columns that hold the id of a tier: (table, column, the condition a row must meet to be rewritten)
TIER_COLUMNS = (("items", "owner", "permanent_key IS NULL"), ("items", "assignee", "permanent_key IS NULL"), ("proposals", "tier", "1"))


def count_rows(database: DeckDatabase, child_prefix: str) -> int:
    """How many tier ids of the book begin with `child_prefix` (the id of a child agent and the separator)."""
    with database.reading() as connection:
        return sum(connection.execute(f"SELECT COUNT(*) FROM {table} WHERE substr({column}, 1, ?) = ? AND {condition}",
                                      (len(child_prefix), child_prefix)).fetchone()[0] for table, column, condition in TIER_COLUMNS)


def rewrite_rows(database: DeckDatabase, child_prefix: str, parent_prefix: str) -> int:
    """Write `parent_prefix` in place of `child_prefix` at the start of every tier id that has it, in one transaction. → how many ids were written."""
    with database.transaction() as connection:
        return sum(connection.execute(f"UPDATE {table} SET {column} = ? || substr({column}, ?) WHERE substr({column}, 1, ?) = ? AND {condition}",
                                      (parent_prefix, len(child_prefix) + 1, len(child_prefix), child_prefix)).rowcount
                   for table, column, condition in TIER_COLUMNS)
