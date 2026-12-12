"""One line between two rows: `item_id` needs `other_id` first (`depends`), or the two are related or the same work
(`related`, `duplicate`). A wait on another Deck file carries no title: `other_id` is empty and `external_db` names that
file. Used by the rules and by `store/link_rows.py`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.vocabulary import LinkKind


@dataclass(frozen=True, slots=True)
class Link:
    kind: LinkKind
    item_id: int
    other_id: int | None = None
    external_db: str | None = None
    id: int | None = None
    created_at: str = ""
