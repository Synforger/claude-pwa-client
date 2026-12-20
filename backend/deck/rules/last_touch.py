"""When and in what words the operator last touched a matter, read from the record of the rows it is about. A line of the record is the operator's own
when they wrote it (a human writer) or when a tab wrote it on their words (`operator_said`); the words of it are what they said: the words a tab carried with
`--operator-said`, else the sentence they wrote with a decision (`note`), else their answer. A line with none of these says nothing the operator said, and is not a touch.
Pure over the lines of the record. Used by `doors/your_turn.py`, which tells the screen of each row and each proposal what the operator said last.
"""
from __future__ import annotations

from typing import Any, Sequence

from backend.deck.event import Event
from backend.deck.rules.dates import parse_time
from backend.deck.vocabulary import EventKind, WriterKind


def _words_of(event: Event) -> str:
    """What the operator said in `event`: empty when the line is not theirs or holds no words."""
    said = event.payload.get("operator_said")
    if isinstance(said, str) and said.strip():
        return said.strip()
    if event.writer_kind is not WriterKind.HUMAN:
        return ""
    note = event.payload.get("note")
    if isinstance(note, str) and note.strip():
        return note.strip()
    answer = event.payload.get("answer") if event.kind is EventKind.ANSWERED else None
    spoken = answer.get("to") if isinstance(answer, dict) else None
    return spoken.strip() if isinstance(spoken, str) else ""


def last_touch(*records: Sequence[Event]) -> dict[str, Any] | None:
    """`{at, words}` of the newest line of the operator's own among `records` (the record of a row, of the row above it, of the rows of a bundle), None when they have none."""
    found: list[tuple[Any, str, str]] = []
    for record in records:
        for event in record:
            words = _words_of(event)
            stamp = parse_time(event.at)
            if words and stamp is not None:
                found.append((stamp, event.at, words))
    if not found:
        return None
    _, at, words = max(found, key=lambda one: one[0])
    return {"at": at, "words": words}
