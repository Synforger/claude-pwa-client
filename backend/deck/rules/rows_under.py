"""The rows that stand under a row: its descendants by the tree and by the lines of `LinkKind.THEME` (a theme, a project or a milestone sits under every theme it is tied to), and for a
milestone the projects under it by `parent_id` and the projects and the lower milestones tied to it by a line (`LinkKind.MILESTONE`) with everything under them. A row that stands
under a row twice is one row. Pure. Used by `rules/derived_progress.py`, `rules/situation.py`, `rules/theme_counts.py` and `service/read_service.py`.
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


def tied_rows(subject: Item, items: Sequence[Item], links: Sequence[Link]) -> list[Item]:
    """The rows that stand under `subject` by a line and not by `parent_id`: the rows tied by a theme line to a theme, and the projects and the lower milestones
    tied by a milestone line to a milestone, in the order of `items`."""
    kind = {Level.GOAL: LinkKind.THEME, Level.MILESTONE: LinkKind.MILESTONE}.get(subject.level)
    tied = {link.item_id for link in links if kind is not None and link.kind is kind and link.other_id == subject.id}
    return [item for item in items if item.id in tied]


def rows_under(subject: Item, items: Sequence[Item], links: Sequence[Link] = ()) -> list[Item]:
    """Every row under `subject` (not `subject` itself), parents before their children, each once. Under a milestone: its tied projects and lower milestones and all under them;
    under a theme: what sits under it by `parent_id` and what is tied to it by a theme line, and all under them."""
    children = children_of(items)
    found: list[Item] = []
    seen: set[int] = {subject.id or 0}
    pending = [*children.get(subject.id or 0, []), *tied_rows(subject, items, links)]
    while pending:
        row = pending.pop(0)
        if row.id in seen:
            continue
        seen.add(row.id or 0)
        found.append(row)
        pending.extend([*children.get(row.id or 0, []), *tied_rows(row, items, links)])
    return found
