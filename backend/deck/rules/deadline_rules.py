"""Who may put, change or take off the deadline of a row, and what a deadline must carry: a deadline is a promise, so a tab
may put one only on a row that has none, and only the operator moves or removes one that is there; every write that puts a
deadline names who it was promised to (`deadline_with`). A row that already holds a deadline with no `deadline_with` is left
alone until a write touches its deadline. Pure. Used by `rules/edit_rules.py` and `service/item_insert.py`.
"""
from __future__ import annotations

from backend.deck.item import Item
from backend.deck.rules.required_fields import is_blank
from backend.deck.writer import Writer


def deadline_problems(before: Item | None, after: Item, writer: Writer) -> list[str]:
    """`deadline_fixed` for a tab that changes or removes a deadline that is there, and `deadline_with_required` for a write
    that leaves a deadline with nobody named. `before` is `None` for a row being made. A write that leaves the deadline as it
    was is not asked."""
    old = (before.deadline if before is not None else None) or None
    if (after.deadline or None) == old:
        return []
    problems: list[str] = []
    if old is not None and not writer.is_human:
        problems.append("deadline_fixed")
    if after.deadline and is_blank(after.deadline_with):
        problems.append("deadline_with_required")
    return problems
