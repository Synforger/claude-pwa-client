"""Where a row stands among the themes and the milestones, as the two lists a row of the list carries: `theme_ids` (the themes it sits under, the one of its `parent_id` first, then the
lines in the order they were made; a task has its theme only when it sits directly under one) and `milestone_ids` (the milestones a project or a milestone works toward directly: for a project,
the milestone of its `parent_id` first, then the lines). Pure.
Used by `doors/book_reader.py`.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.theme_links import theme_ids_of
from backend.deck.vocabulary import Level, LinkKind

_TOWARD_MILESTONES = frozenset({Level.PROJECT, Level.MILESTONE})


def milestone_ids_of(item: Item, by_id: Mapping[int | None, Item], links: Sequence[Link]) -> list[int]:
    """The milestones the row works toward, the one it has by `parent_id` first (a project), then the lines of `LinkKind.MILESTONE` in the order they were made."""
    if item.level not in _TOWARD_MILESTONES:
        return []
    first = [item.parent_id] if item.parent_id is not None and (parent := by_id.get(item.parent_id)) is not None and parent.level is Level.MILESTONE else []
    later = [link.other_id for link in links if link.kind is LinkKind.MILESTONE and link.item_id == item.id and link.other_id is not None]
    return list(dict.fromkeys([*first, *later]))


def place_fields(item: Item, by_id: Mapping[int | None, Item], links: Sequence[Link]) -> dict[str, Any]:
    """`theme_ids` and `milestone_ids` of the row (both empty lists where the row has none)."""
    return {"theme_ids": theme_ids_of(item, by_id, links), "milestone_ids": milestone_ids_of(item, by_id, links)}
