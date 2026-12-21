"""How a project and a milestone are going, judged by Deck from the open rows under them and never set by hand: `late` when a row that is open is past its due day
(or its deadline), `at_risk` when its own end day is `DATE_SOON_DAYS` days away or less while rows under it are still open, when a waiting row's next-check
day has passed, or when what is left of the estimate in hours does not fit in the days to its end day (`WORK_HOURS_PER_DAY` a day), `on_track` otherwise. The
reasons come with it as sentences the screen shows. A milestone is judged by its own day and the open tasks under the projects tied to it (`rules/rows_under.py`; the
projects themselves are judged on their own). Pure. Used by
`service/read_service.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.dates import parse_date
from backend.deck.rules.rows_under import children_of, rows_under
from backend.deck.rules.thresholds import DATE_SOON_DAYS, WORK_HOURS_PER_DAY
from backend.deck.rules.wait_rules import next_check_has_passed
from backend.deck.vocabulary import CLOSED_STATES, Health, Level

# The levels that are judged.
JUDGED_LEVELS = frozenset({Level.PROJECT, Level.MILESTONE})


@dataclass(frozen=True, slots=True)
class Situation:
    """`level` is how it goes (the words of `Health`, which the owner's own setting uses too); `why` is a sentence for each reason, empty for `on_track`."""

    level: Health
    why: tuple[str, ...]


def situation_all(items: Sequence[Item], links: Sequence[Link], today: date) -> dict[int, Situation]:
    """The situation of every project and milestone of `items` (every row of the file), by id."""
    return {item.id: situation_of(item, items, links, today) for item in items if item.level in JUDGED_LEVELS and item.id is not None}


def situation_of(subject: Item, items: Sequence[Item], links: Sequence[Link], today: date) -> Situation:
    """The situation of `subject` (a project or a milestone) on `today`; `items` is every row of the file and `links` every line."""
    under = [row for row in rows_under(subject, items, links) if subject.level is not Level.MILESTONE or row.level is not Level.PROJECT]
    open_under = [row for row in under if row.state not in CLOSED_STATES]
    open_rows = open_under if subject.state in CLOSED_STATES else [subject, *open_under]
    own_day = _end_day(subject)
    late_reasons = _late_reasons(open_rows, today)
    risk_reasons = [*_soon_reasons(subject, own_day, open_under, today), *_stale_wait_reasons(open_rows, today),
                    *_estimate_reasons(subject, own_day, open_under, children_of(items), today)]
    if late_reasons:
        return Situation(Health.LATE, tuple(late_reasons + risk_reasons))
    return Situation(Health.AT_RISK if risk_reasons else Health.ON_TRACK, tuple(risk_reasons))


def _end_day(row: Item) -> date | None:
    """The first of the row's due day and deadline."""
    days = [day for day in (parse_date(row.due), parse_date(row.deadline)) if day is not None]
    return min(days, default=None)


def _late_reasons(open_rows: Sequence[Item], today: date) -> list[str]:
    past = sorted(((day, row) for row in open_rows if (day := _end_day(row)) is not None and day < today), key=lambda found: (found[0], found[1].id or 0))
    if not past:
        return []
    day, oldest = past[0]
    return [f"期日を過ぎた開いた行が {len(past)} 本あります (いちばん古い: 「{oldest.title}」{day:%m-%d})"]


def _soon_reasons(subject: Item, own_day: date | None, open_under: Sequence[Item], today: date) -> list[str]:
    if subject.state in CLOSED_STATES or own_day is None or not open_under or not 0 <= (own_day - today).days <= DATE_SOON_DAYS:
        return []
    days = (own_day - today).days
    when = "期日は今日で" if days == 0 else f"期日まで {days} 日で"
    return [f"{when}、開いた行が {len(open_under)} 本残っています"]


def _stale_wait_reasons(open_rows: Sequence[Item], today: date) -> list[str]:
    stale = [row for row in open_rows if next_check_has_passed(row, today)]
    return [f"次に当てる日を過ぎた待ちが {len(stale)} 本あります"] if stale else []


def _estimate_reasons(subject: Item, own_day: date | None, open_under: Sequence[Item], children: dict[int, list[Item]], today: date) -> list[str]:
    """What is left of the estimate (in hours, over the open rows that hold nothing under them) against the working hours of the days to the end day."""
    if subject.state in CLOSED_STATES or own_day is None or own_day < today:
        return []
    left = sum(max(0.0, (row.estimate_hours or 0.0) - (row.actual_hours or 0.0)) for row in open_under
               if row.estimate_hours is not None and not children.get(row.id or 0))
    days = (own_day - today).days
    room = days * WORK_HOURS_PER_DAY
    if left <= room:
        return []
    return [f"見積もりの残り {left:g} 時間が、期日までの {days} 日 ({room:g} 時間) に収まりません"]
