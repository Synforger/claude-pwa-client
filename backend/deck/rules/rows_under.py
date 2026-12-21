"""The rows that stand under a row: its descendants by the tree, and for a milestone (which has no parent and no child) the projects tied to it by a
line (`LinkKind.MILESTONE`) with everything under them. Pure. Used by `rules/derived_progress.py`, `rules/situation.py` and `doors/timeline_view.py`.
"""
from __future__ import annotations

from typing import Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.vocabulary import Level, LinkKind


def children_of(items: Sequence[Item]) -> dict[int, list[Item]]:
    """The rows just under each row, by the id of the row above (the order of `items`)."""
    found: dict[int, list[Item]] = {}
    for item in items:
        if item.parent_id is not None:
            found.setdefault(item.parent_id, []).append(item)
    return found


def tied_projects(milestone_id: int, items: Sequence[Item], links: Sequence[Link]) -> list[Item]:
    """The projects that work toward the milestone (a line of the kind `milestone` from the project to it), in the order of `items`."""
    tied = {link.item_id for link in links if link.kind is LinkKind.MILESTONE and link.other_id == milestone_id}
    return [item for item in items if item.id in tied and item.level is Level.PROJECT]


def rows_under(subject: Item, items: Sequence[Item], links: Sequence[Link] = ()) -> list[Item]:
    """Every row under `subject` (not `subject` itself), parents before their children. Under a milestone: its tied projects and all under them."""
    children = children_of(items)
    roots = tied_projects(subject.id or 0, items, links) if subject.level is Level.MILESTONE else children.get(subject.id or 0, [])
    found: list[Item] = []
    seen: set[int] = {subject.id or 0}
    pending = list(roots)
    while pending:
        row = pending.pop(0)
        if row.id in seen:
            continue
        seen.add(row.id or 0)
        found.append(row)
        pending.extend(children.get(row.id or 0, []))
    return found
