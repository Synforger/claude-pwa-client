"""What a theme says in place of a state: how many rows under it are open and how many of those are past their day. A theme has no state, no progress and no
situation to show, so this is all it counts: every row under it (`rules/rows_under.py`: by `parent_id`, by theme lines, through milestones to their projects), each
counted once however many ways it is under the theme. Pure. Used by `doors/progress_view.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.rows_under import rows_under
from backend.deck.rules.situation import end_day
from backend.deck.vocabulary import CLOSED_STATES, Level


@dataclass(frozen=True, slots=True)
class ThemeCounts:
    """`open` is the rows under the theme that are not done or cancelled; `late` is those of them whose due day or deadline (the earlier) is before today."""

    open: int
    late: int


def theme_counts_all(items: Sequence[Item], links: Sequence[Link], today: date) -> dict[int, ThemeCounts]:
    """The counts of every theme of `items` (every row of the file), by id."""
    return {item.id: theme_counts_of(item, items, links, today) for item in items if item.level is Level.GOAL and item.id is not None}


def theme_counts_of(theme: Item, items: Sequence[Item], links: Sequence[Link], today: date) -> ThemeCounts:
    """The counts of `theme` on `today`."""
    open_rows = [row for row in rows_under(theme, items, links) if row.state not in CLOSED_STATES]
    return ThemeCounts(open=len(open_rows), late=sum(1 for row in open_rows if (day := end_day(row)) is not None and day < today))

