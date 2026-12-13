"""Which standing rows are strays: the rows a book holds for a tier whose agent this machine does not have, and that nobody ever
touched. A test that placed tabs of invented agents (`agent_a`) once made them in a real book. A row is a stray only when all
of it holds: it is a standing row (it has a permanent key), its tier id names an agent that is not among the machine's agents,
nothing was ever done on it (the one event it has is its making; no link, label or notice), and every row under it is a stray
too, and the standing row above it is one (so a task a person put under a stray project keeps the project, and the project
keeps its waiting task). Pure. Used by `doors/stray_standing.py`.
"""
from __future__ import annotations

from dataclasses import dataclass

#: What stands between the agent and the tier in a tier id (the same character as `doors/tier_id.py`; a rule cannot import a door)
SEPARATOR = ":"



@dataclass(frozen=True, slots=True)
class BookRow:
    """What the judgement needs of a row: its number, the row above it, the tier id it is made for (the `owner` or the
    `assignee`, None for a row with neither), whether it is a standing row, and whether nothing was ever done on it."""

    id: int
    parent_id: int | None
    tier_id: str | None
    standing: bool
    untouched: bool


def stray_ids(rows: list[BookRow], agents: frozenset[str]) -> list[int]:
    """The numbers of the stray standing rows, in the order of the rows. Nothing is a stray when `agents` is empty (a machine
    that names no agent cannot say which are missing)."""
    if not agents:
        return []
    strays = {row.id for row in rows if _is_candidate(row, agents)}
    children: dict[int, list[int]] = {}
    for row in rows:
        if row.parent_id is not None:
            children.setdefault(row.parent_id, []).append(row.id)
    standing_above = {row.id: row.parent_id for row in rows if row.parent_id is not None and _standing(rows, row.parent_id)}
    changed = True
    while changed:
        changed = False
        for row_id in sorted(strays):
            above = standing_above.get(row_id)
            if any(child not in strays for child in children.get(row_id, ())) or (above is not None and above not in strays):
                strays.discard(row_id)
                changed = True
    return [row.id for row in rows if row.id in strays]


def _standing(rows: list[BookRow], row_id: int) -> bool:
    """Whether the row is a tier's standing row (the one daily goal above them all names no tier, and belongs to none)."""
    return any(row.id == row_id and row.standing and row.tier_id for row in rows)


def _is_candidate(row: BookRow, agents: frozenset[str]) -> bool:
    if not (row.standing and row.untouched and row.tier_id):
        return False
    agent_id, separator, tier = row.tier_id.partition(SEPARATOR)
    return bool(separator and agent_id and tier) and agent_id not in agents
