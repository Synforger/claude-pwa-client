"""A milestone sitting under another milestone, by a line of `LinkKind.MILESTONE` (`item_id` the lower, `other_id` the upper): the lower day may not be after
the upper day (`milestone_after_upper`) and a milestone never ends up under itself, however far (`milestone_cycle`). Pure. Used by `rules/link_rules.py` and
`rules/rows_under.py`.
"""
from __future__ import annotations

from typing import Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.dates import parse_date
from backend.deck.vocabulary import LinkKind


def nesting_problems(lower: Item, upper: Item, links: Sequence[Link]) -> list[str]:
    """The codes of everything wrong with the milestone `lower` sitting under the milestone `upper`: `milestone_cycle` when `upper` sits under `lower` already, and
    `milestone_after_upper` when both hold a day and the lower one is the later."""
    if lower.id is not None and upper.id is not None and sits_under(upper.id, lower.id, links):
        return ["milestone_cycle"]
    lower_day, upper_day = parse_date(lower.due), parse_date(upper.due)
    if lower_day is not None and upper_day is not None and lower_day > upper_day:
        return ["milestone_after_upper"]
    return []


def sits_under(milestone_id: int, above_id: int, links: Sequence[Link]) -> bool:
    """Whether the milestone `milestone_id` is `above_id`, or sits under it, directly or through others."""
    upper: dict[int, list[int]] = {}
    for link in links:
        if link.kind is LinkKind.MILESTONE and link.other_id is not None:
            upper.setdefault(link.item_id, []).append(link.other_id)
    seen: set[int] = set()
    pending = [milestone_id]
    while pending:
        current = pending.pop()
        if current == above_id:
            return True
        if current in seen:
            continue
        seen.add(current)
        pending.extend(upper.get(current, []))
    return False
