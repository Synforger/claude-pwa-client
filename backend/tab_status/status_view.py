"""What `GET /tab-status` answers, as plain counts of what was read: the tickets the tab holds (by state and mark) and its
child tabs (how long the quietest one has done nothing, the tokens their conversations took). Pure: no file, no tab, no
clock (= the caller passes the day and the time). A figure that could not be read is None or counted apart, never 0.

Used by `routes/tab_status.py` with what `ticket_facts.py` and `child_facts.py` read.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from backend.tickets import ticket_view
from backend.tickets.ticket_index import OPEN, WAITING, WAITING_OPERATOR

#: The marks in the order the answer gives them
MARKS = (ticket_view.OVERDUE, ticket_view.DUE_SOON, ticket_view.WAITING_STALE, ticket_view.IDLE)
#: The states in which a mark of age can apply (= it needs the time of the last line a tab wrote)
AGED_STATES = (OPEN, WAITING)


@dataclass(frozen=True)
class TicketFacts:
    """One ticket the tab holds that is not closed. `last_tab_at` is the time of the last line a tab wrote ("" when no tab
    wrote one), None when it could not be read."""
    status: str
    due: str | None
    last_tab_at: str | None


@dataclass(frozen=True)
class ChildFacts:
    """One child tab. `last_activity` (unix seconds) is when its conversation last did anything and `tokens` what its
    conversations took; both are None when the child has no conversation record."""
    last_activity: float | None
    tokens: int | None


def tickets_view(tickets: Sequence[TicketFacts], unanswered: Sequence[str], today: date, now: datetime) -> dict:
    """`unanswered` names the machines whose tickets are missing from the counts because they did not answer.
    `age_unread` counts the tickets whose marks of age are unknown (= `waiting_stale` and `idle` may be higher)."""
    found = [mark for ticket in tickets
             for mark in ticket_view.marks(ticket.status, ticket.due, ticket.last_tab_at or "", today, now)]
    return {"held": len(tickets),
            "waiting": sum(1 for ticket in tickets if ticket.status == WAITING),
            "waiting_operator": sum(1 for ticket in tickets if ticket.status == WAITING_OPERATOR),
            "marks": {mark: found.count(mark) for mark in MARKS},
            "age_unread": sum(1 for ticket in tickets if ticket.status in AGED_STATES and ticket.last_tab_at is None),
            "unanswered": list(unanswered)}


def children_view(children: Sequence[ChildFacts], now_sec: float) -> dict:
    """`oldest_activity_sec` is the longest time any child has done nothing and `tokens` the sum over the children; both
    cover only the children that have a record (`without_record` counts the others) and are None when none has one."""
    active = [child.last_activity for child in children if child.last_activity is not None]
    taken = [child.tokens for child in children if child.tokens is not None]
    return {"count": len(children),
            "oldest_activity_sec": max(0, int(now_sec - min(active))) if active else None,
            "tokens": sum(taken) if taken else None,
            "without_record": sum(1 for child in children if child.last_activity is None)}
