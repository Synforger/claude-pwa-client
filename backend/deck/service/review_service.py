"""What the operator is told of the changes a tab made on its own: the lines of the record not yet seen, and the mark that they were
seen (a line of kind `reviewed` that names the line, written by the operator). Used by `doors/changes_view.py`, `doors/your_turn.py` and
`routes/deck_operator.py`.
"""
from __future__ import annotations

from typing import Sequence

from backend.deck.event import Event
from backend.deck.rules.review_lines import unseen_lines
from backend.deck.store import event_log
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind
from backend.deck.writer import Writer


def unseen_changes(database: DeckDatabase) -> list[Event]:
    """The lines a tab wrote on its own that the operator has not seen, newest first."""
    with database.reading() as connection:
        return unseen_lines(event_log.read_review_lines(connection))


def mark_seen(database: DeckDatabase, writer: Writer, event_ids: Sequence[int], *, at: str | None = None) -> int:
    """Write that the operator saw each line of `event_ids` that is a line of this kind not yet seen. → how many were marked
    (a number that is not such a line, or a line already seen, is left)."""
    now = database.stamp(at)
    with database.transaction() as connection:
        waiting = {line.id: line for line in unseen_lines(event_log.read_review_lines(connection))}
        marked = [waiting[event_id] for event_id in dict.fromkeys(event_ids) if event_id in waiting]
        for line in marked:
            event_log.append(connection, line.item_id, now, writer, EventKind.REVIEWED, {"event_id": line.id})
    return len(marked)
