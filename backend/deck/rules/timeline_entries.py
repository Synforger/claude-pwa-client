"""The timeline of a page, newest first: for each row in its scope that is done, one entry at the time the record moved it into done (`done`: the first paragraph of its proof, up to
the first blank line, is the line and the rest of the proof, a line each, are the references to what was made), for each decision written in the work done on a row (`decided`: a
`logged` line of the record with a `decided`), and for each answer the operator gave to a question of a row (`answered`: an `answered` line). Pure. Used by `doors/timeline_view.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Mapping, Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.dates import parse_time
from backend.deck.vocabulary import EventKind, State


class TimelineKind(StrEnum):
    DONE = "done"
    DECIDED = "decided"
    ANSWERED = "answered"


@dataclass(frozen=True, slots=True)
class TimelineEntry:
    """One thing that happened in the scope of a page: when (a moment with its offset), what kind, on which row, and the words."""

    at: datetime
    kind: TimelineKind
    item_id: int
    title: str
    line: str
    refs: tuple[str, ...] = ()


def timeline_of(rows: Sequence[Item], events: Sequence[Event], done_times: Mapping[int, str]) -> list[TimelineEntry]:
    """The entries of `rows` (the scope of a page), newest first. `events` is the record of those rows; `done_times` is the time each row was last moved into done, by id
    (a row done with no such line is put at the time it was last written)."""
    by_id = {row.id: row for row in rows}
    entries = [entry for row in rows if row.state is State.DONE if (entry := _done_entry(row, done_times)) is not None]
    for event in events:
        row = by_id.get(event.item_id)
        if row is not None and (entry := _event_entry(row, event)) is not None:
            entries.append(entry)
    return sorted(entries, key=lambda entry: (entry.at, entry.item_id, list(TimelineKind).index(entry.kind)), reverse=True)


def proof_parts(proof: str | None) -> tuple[str, tuple[str, ...]]:
    """`(line, refs)` of a proof of done: the lines up to the first blank line, and the lines after it that hold something, each cut of its spaces."""
    lines = [line.strip() for line in (proof or "").splitlines()]
    while lines and not lines[0]:
        lines.pop(0)
    blank = next((place for place, line in enumerate(lines) if not line), len(lines))
    return "\n".join(lines[:blank]), tuple(line for line in lines[blank:] if line)


def _done_entry(row: Item, done_times: Mapping[int, str]) -> TimelineEntry | None:
    moment = parse_time(done_times.get(row.id or 0) or row.updated_at)
    if moment is None:
        return None
    line, refs = proof_parts(row.done_evidence)
    return TimelineEntry(moment, TimelineKind.DONE, row.id or 0, row.title, line, refs)


def _event_entry(row: Item, event: Event) -> TimelineEntry | None:
    moment = parse_time(event.at)
    if moment is None:
        return None
    if event.kind is EventKind.LOGGED:
        decided = event.payload.get("decided")
        text, kind = (decided.strip() if isinstance(decided, str) else ""), TimelineKind.DECIDED
    elif event.kind is EventKind.ANSWERED:
        answer = event.payload.get("answer")
        spoken = answer.get("to") if isinstance(answer, dict) else None
        text, kind = (proof_parts(spoken)[0] if isinstance(spoken, str) else ""), TimelineKind.ANSWERED
    else:
        return None
    return TimelineEntry(moment, kind, row.id or 0, row.title, text) if text else None
