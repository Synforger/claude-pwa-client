"""Which tab of each tier wrote a book last: what says on which machine a tier's tab is. A tab's tier is read from the lines that name it (`by_tier`);
a tab that only took rows up is read as the tier of the rows it took. Pure. Used by `rules/stall_digest.py`.
"""
from __future__ import annotations

from typing import Mapping, Sequence

from backend.deck.event import Event
from backend.deck.vocabulary import EventKind, WriterKind
from backend.deck.writer import CHECK_WRITER_ID


def last_writers_of_tiers(events: Sequence[Event], assignees: Mapping[int, str | None]) -> dict[str, str]:
    """{tier id: the id of the tab of that tier that wrote last}. `events` are oldest first, `assignees` gives who holds each row."""
    lines = [event for event in events if event.writer_kind is WriterKind.TAB and event.writer_id != CHECK_WRITER_ID]
    tiers: dict[str, str] = {}
    for event in lines:
        if isinstance(event.payload.get("by_tier"), str):
            tiers[event.writer_id] = event.payload["by_tier"]
    for event in lines:
        holder = assignees.get(event.item_id)
        if event.kind is EventKind.STARTED and holder and event.writer_id not in tiers:
            tiers[event.writer_id] = holder
    return {tiers[event.writer_id]: event.writer_id for event in lines if event.writer_id in tiers}
