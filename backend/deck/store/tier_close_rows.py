"""The reads and the marks the closing of a tier needs (`doors/tier_close.py`): which rows of a book belong to a tier, the mark
`hidden_at` with `hidden_by_tier` on them, and the clearing of that mark. A row belongs to a tier when its `owner` is the tier's id or
starts with the id and a `/` (a tier below it), or when it lies under such a row (every row below it, by `parent_id`). The match is
made with `substr`, not `LIKE`, since a tier's name may hold `_` and `%`; the `/` after the id keeps `agent:tiers/Deck2` out of
`agent:tiers/Deck`. A row hidden before is never touched, so the closing leaves it as it was and the opening never brings it back.
A row is not removed and its state is not changed. Used by `doors/tier_close.py`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.store.deck_database import DeckDatabase

TIER_SEPARATOR = "/"

# The rows of the tier: the ones its id owns or a tier below it owns, and everything under them. `:id` is the tier's id, `:prefix`
# its id and the separator.
_IN_TIER = """
WITH RECURSIVE tier_rows(id) AS (
    SELECT id FROM items WHERE owner = :id OR substr(owner, 1, length(:prefix)) = :prefix
    UNION
    SELECT child.id FROM items child JOIN tier_rows ON child.parent_id = tier_rows.id
)
"""

_TO_HIDE = _IN_TIER + "SELECT id, permanent_key IS NOT NULL FROM items WHERE id IN (SELECT id FROM tier_rows) AND hidden_at IS NULL ORDER BY id"

# The rows outside the tier that a tab of the tier is assigned: not in the set above, not hidden, and held by the tier or below it.
_ASSIGNED_ELSEWHERE = _IN_TIER + """
SELECT id FROM items
WHERE id NOT IN (SELECT id FROM tier_rows) AND hidden_at IS NULL
  AND (assignee = :id OR substr(assignee, 1, length(:prefix)) = :prefix)
ORDER BY id
"""


@dataclass(frozen=True, slots=True)
class Hidden:
    """What the closing hides in one book: the rows' numbers and how many of them are standing rows."""
    ids: tuple[int, ...] = ()
    permanent_count: int = 0


def _parameters(database: DeckDatabase, tier_id: str) -> dict[str, str]:
    """The id and the prefix a row's tier is matched with: in the form the rows of this book are kept in."""
    written = database.parties.written(tier_id) or tier_id
    return {"id": written, "prefix": written + TIER_SEPARATOR}


def rows_to_hide(database: DeckDatabase, tier_id: str) -> Hidden:
    """The rows of the tier that are not hidden yet."""
    with database.reading() as connection:
        found = connection.execute(_TO_HIDE, _parameters(database, tier_id)).fetchall()
    return Hidden(tuple(row[0] for row in found), sum(bool(row[1]) for row in found))


def assigned_elsewhere(database: DeckDatabase, tier_id: str) -> list[int]:
    """The numbers of the rows outside the tier that the tier (or one below it) is assigned, and that are shown."""
    with database.reading() as connection:
        return [row[0] for row in connection.execute(_ASSIGNED_ELSEWHERE, _parameters(database, tier_id))]


def hide_tier_rows(database: DeckDatabase, tier_id: str) -> Hidden:
    """Mark the rows of the tier that are not hidden `hidden_at` now and `hidden_by_tier`, in one transaction. → what was marked."""
    with database.transaction() as connection:
        found = connection.execute(_TO_HIDE, _parameters(database, tier_id)).fetchall()
        ids = [row[0] for row in found]
        if ids:
            marks = ",".join("?" * len(ids))
            connection.execute(f"UPDATE items SET hidden_at = ?, hidden_by_tier = ? WHERE id IN ({marks}) AND hidden_at IS NULL",
                               [database.stamp(), tier_id, *ids])
    return Hidden(tuple(ids), sum(bool(row[1]) for row in found))


def rows_to_restore(database: DeckDatabase, tier_id: str) -> int:
    """How many rows the closing of exactly this tier hid."""
    with database.reading() as connection:
        return connection.execute("SELECT COUNT(*) FROM items WHERE hidden_by_tier = ?", (tier_id,)).fetchone()[0]


def restore_tier_rows(database: DeckDatabase, tier_id: str) -> int:
    """Clear `hidden_at` and `hidden_by_tier` of the rows the closing of exactly this tier hid, in one transaction. → how many rows."""
    with database.transaction() as connection:
        return connection.execute("UPDATE items SET hidden_at = NULL, hidden_by_tier = NULL WHERE hidden_by_tier = ?",
                                  (tier_id,)).rowcount
