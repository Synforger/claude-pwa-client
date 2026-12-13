"""The forks Deck made, as the list shows them: for each row of the book that a fork holds, the fork's tab, its title and whether
it sleeps. Pure over the rows and the table of tabs. Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

from typing import Any, Sequence

from backend._common.state import sessions_meta


def forks_of(rows: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """By the id of a row (as a string): `{tab, title, asleep}` of the fork that is its `counterpart_tab`. A row whose counterpart
    is no fork Deck made, or is gone, has no entry."""
    found: dict[str, dict[str, Any]] = {}
    for row in rows:
        meta = sessions_meta.get(row.get("counterpart_tab") or "")
        if meta is not None and meta.deck_fork is not None:
            found[str(row["id"])] = {"tab": meta.id, "title": meta.title, "asleep": meta.sleep is not None}
    return found
