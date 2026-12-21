"""Which themes a row sits under: the first is its `parent_id`, the later ones are lines of `LinkKind.THEME` (`item_id` the row, `other_id` the theme). A theme, a
project and a milestone may sit under any number of themes; a task and a request sit under one row only, so they take no such line (`theme_link_not_for_task`),
and a theme never ends up under itself, however far (`theme_cycle`). Pure. Used by `rules/link_rules.py`, `service/item_service.py`, `rules/theme_counts.py`
and `doors/book_reader.py`.
"""
from __future__ import annotations

from typing import Mapping, Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.vocabulary import Level, LinkKind

# The levels that may sit under several themes.
THEMED_LEVELS = frozenset({Level.GOAL, Level.PROJECT, Level.MILESTONE})


def theme_ids_of(item: Item, rows_by_id: Mapping[int | None, Item], links: Sequence[Link]) -> list[int]:
    """The themes the row sits under, the one it has by `parent_id` first, then the lines of `LinkKind.THEME` in the order they were made. A task sits under its
    theme only when it has no project above it; a request under none."""
    first = [item.parent_id] if item.parent_id is not None and (parent := rows_by_id.get(item.parent_id)) is not None and parent.level is Level.GOAL else []
    if item.level not in THEMED_LEVELS:
        return first if item.level is Level.TASK else []
    later = [link.other_id for link in links if link.kind is LinkKind.THEME and link.item_id == item.id and link.other_id is not None]
    return list(dict.fromkeys([*first, *later]))


def theme_link_problems(item: Item, other: Item, rows: Sequence[Item], links: Sequence[Link]) -> list[str]:
    """The codes of everything wrong with `item` sitting under the theme `other` by a line: a task or a request (`theme_link_not_for_task`), a row that is not a theme
    (`theme_link_to_theme_only`), a theme the row sits under by `parent_id` already (`theme_already_parent`) and a theme that would sit under itself (`theme_cycle`)."""
    if item.level not in THEMED_LEVELS:
        return ["theme_link_not_for_task"]
    if other.level is not Level.GOAL:
        return ["theme_link_to_theme_only"]
    if item.parent_id == other.id:
        return ["theme_already_parent"]
    if item.level is Level.GOAL and item.id is not None and other.id is not None and makes_theme_cycle(item.id, other.id, rows, links):
        return ["theme_cycle"]
    return []


def makes_theme_cycle(theme_id: int, under_id: int, rows: Sequence[Item], links: Sequence[Link]) -> bool:
    """Whether the theme `theme_id` sitting under the theme `under_id` would close a loop: `under_id` is `theme_id`, or already sits under it, by `parent_id` or by lines."""
    by_id = {row.id: row for row in rows}
    seen: set[int] = set()
    pending = [under_id]
    while pending:
        current = pending.pop()
        if current == theme_id:
            return True
        if current in seen or (row := by_id.get(current)) is None:
            continue
        seen.add(current)
        pending.extend(theme_ids_of(row, by_id, links))
    return False
