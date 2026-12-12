"""What `GET /tab-status` answers, as plain counts of what was read: the tab's child tabs (how long the quietest one has done
nothing, the tokens their conversations took). Pure: no file, no tab, no clock (= the caller passes the time). A figure that could
not be read is None or counted apart, never 0.

Used by `routes/tab_status.py` with what `child_facts.py` read.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ChildFacts:
    """One child tab. `last_activity` (unix seconds) is when its conversation last did anything and `tokens` what its
    conversations took; both are None when the child has no conversation record."""
    last_activity: float | None
    tokens: int | None


def children_view(children: Sequence[ChildFacts], now_sec: float) -> dict:
    """`oldest_activity_sec` is the longest time any child has done nothing and `tokens` the sum over the children; both
    cover only the children that have a record (`without_record` counts the others) and are None when none has one."""
    active = [child.last_activity for child in children if child.last_activity is not None]
    taken = [child.tokens for child in children if child.tokens is not None]
    return {"count": len(children),
            "oldest_activity_sec": max(0, int(now_sec - min(active))) if active else None,
            "tokens": sum(taken) if taken else None,
            "without_record": sum(1 for child in children if child.last_activity is None)}
