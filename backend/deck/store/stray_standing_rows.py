"""The reads and the hiding the move of stray standing rows needs (`doors/stray_standing.py`): every row of a book that is not hidden
yet, as the judgement (`rules/stray_standing.py`) sees it, and the mark `hidden_at` on the rows it names. A row is not removed:
the events of a row are only added (a trigger refuses a delete), so the record stays and the row is left out of the lists. Used
by `doors/stray_standing.py`.
"""
from __future__ import annotations

from backend.deck.rules.stray_standing import BookRow
from backend.deck.store.deck_database import DeckDatabase

CREATED = "created"

_ROWS = """
SELECT i.id, i.parent_id, COALESCE(i.owner, i.assignee), i.permanent_key IS NOT NULL,
       NOT EXISTS (SELECT 1 FROM events e WHERE e.item_id = i.id AND e.kind != ?)
       AND NOT EXISTS (SELECT 1 FROM links l WHERE l.item_id = i.id OR l.other_id = i.id)
       AND NOT EXISTS (SELECT 1 FROM item_labels b WHERE b.item_id = i.id)
       AND NOT EXISTS (SELECT 1 FROM pending_notices n WHERE n.item_id = i.id)
FROM items i WHERE i.hidden_at IS NULL ORDER BY i.id
"""


def book_rows(database: DeckDatabase) -> list[BookRow]:
    """Every row of the book that is not hidden, as the judgement of the strays needs it."""
    with database.reading() as connection:
        return [BookRow(row_id, parent_id, tier_id, bool(standing), bool(untouched))
                for row_id, parent_id, tier_id, standing, untouched in connection.execute(_ROWS, (CREATED,))]


def hide_rows(database: DeckDatabase, ids: list[int]) -> int:
    """Mark the rows `ids` hidden now, in one transaction. → how many rows were marked."""
    if not ids:
        return 0
    marks = ",".join("?" * len(ids))
    with database.transaction() as connection:
        return connection.execute(f"UPDATE items SET hidden_at = ? WHERE id IN ({marks}) AND hidden_at IS NULL",
                                  [database.stamp(), *ids]).rowcount
