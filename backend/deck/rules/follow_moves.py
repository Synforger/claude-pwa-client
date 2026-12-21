"""What the look at the days of the rows tells: a waiting row whose next-check day has passed (told once for each day), and a row whose due day was fitted to something that has since moved (told once for each move).
What was seen is a line of the record of the row (`EventKind.PATROLLED`, written by Deck's own writer): `{"next_check": <day>}` when the passed day was told, `{"due_follow": {"target": <what the day follows>, "seen": <its value>}}`
for what the follow stood at when it was last looked at. The first look at a follow only notes where it stands (nothing is told: nothing moved that Deck saw). Pure over the rows, the record
and the values it is given. Used by `service/follow_check_service.py`.
"""
from __future__ import annotations

from typing import Mapping, Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.due_follows import AFTER_KIND, DEADLINE_KIND, EVENT_KIND, Follow, parse_follow
from backend.deck.vocabulary import CLOSED_STATES, EventKind, State

NEXT_CHECK_KEY = "next_check"
FOLLOW_KEY = "due_follow"
# What a value reads as when the row or the event a day follows is gone, or holds none.
GONE = "(無し)"
# The open states a due day is followed in (a provisional row is not yet anyone's, a closed one has no day to keep).
FOLLOWING_STATES = frozenset(State) - CLOSED_STATES - {State.PROVISIONAL}


def next_check_was_told(day: str, record: Sequence[Event]) -> bool:
    """Whether the passing of the next-check day `day` was told already."""
    return any(event.kind is EventKind.PATROLLED and event.payload.get(NEXT_CHECK_KEY) == day for event in record)


def followed_value(follow: Follow, by_id: Mapping[int | None, Item], event_times: Mapping[str, tuple[str, str]]) -> str:
    """What the thing a day follows stands at now: the deadline of the row (`deadline`), the due day of the row (`after`), the start and the end of the event (`event`); `GONE` when it is not there or holds none."""
    if follow.kind == EVENT_KIND:
        times = event_times.get(follow.target)
        return f"{times[0]} 〜 {times[1]}" if times else GONE
    row = by_id.get(int(follow.target))
    value = (row.deadline if follow.kind == DEADLINE_KIND else row.due) if row is not None else None
    return value or GONE


def followed_row(item: Item) -> Follow | None:
    """The follow of an open row that keeps one to be looked at (`deadline`, `event`, `after`); None for a row with none, for the operator's word and for a row that is not open."""
    found = parse_follow(item.due_follows)
    if not isinstance(found, Follow) or found.kind not in (DEADLINE_KIND, EVENT_KIND, AFTER_KIND) or item.state not in FOLLOWING_STATES:
        return None
    return found


def last_seen(follow: Follow, record: Sequence[Event]) -> str | None:
    """What the follow stood at when it was last looked at (the line of the record that noted it); None when it never was."""
    for event in reversed(record):
        noted = event.payload.get(FOLLOW_KEY) if event.kind is EventKind.PATROLLED else None
        if isinstance(noted, dict) and noted.get("target") == follow.line:
            return str(noted.get("seen"))
    return None


def moved_detail(follow: Follow, before: str, after: str) -> str:
    """The words that say what a due day followed moved: what it follows and from where to where."""
    what = {DEADLINE_KIND: f"行 {follow.target} の締切", AFTER_KIND: f"行 {follow.target} の期日", EVENT_KIND: f"予定 {follow.target} の時刻"}[follow.kind]
    return f"{what}が {before} から {after} に動きました"
