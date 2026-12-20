"""What the operator is told of the changes a tab made on its own: the lines of the record not yet seen, and the mark that they were
seen (a line of kind `reviewed` that names the line, written by the operator). Used by `doors/changes_view.py`, `doors/your_turn.py` and
`routes/deck_operator.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from backend.deck.event import Event
from backend.deck.notice import NOTE_BREAK, Notice
from backend.deck.rules.dates import local_day
from backend.deck.rules.proposal_rules import one_line
from backend.deck.rules.review_lines import unseen_lines
from backend.deck.store import event_log
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, NoticeKind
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


@dataclass(frozen=True, slots=True)
class Looked:
    """What the operator's look at some changes did: how many lines were marked, and whom to tell (the tab that wrote them)."""

    marked: int
    notices: tuple[Notice, ...]


# What each way of looking at the changes tells the tab that wrote them, and whether it tells with no sentence: putting a change back is always told (the tab would
# otherwise go on as if it stood), only seeing it is told when the operator wrote something.
LOOKS = {"seen": (NoticeKind.SEEN, False), "reverted": (NoticeKind.REVERTED, True)}


def look_at_changes(database: DeckDatabase, writer: Writer, event_ids: Sequence[int], *, how: str, note: str | None = None, label: str | None = None,
                    at: str | None = None) -> Looked:
    """`mark_seen`, with the way the operator looked (`seen`, or `reverted` when they put the changes back first) and the sentence they wrote with it. The sentence is a line
    (`noted`) of the record of each row the lines are of, and the tab that wrote the lines is told with it (`label` is what the card is called, `<day> の <n> 件` when the
    caller gives none). → the lines marked and the notices, one for each tab."""
    kind, tells_empty = LOOKS[how]
    words = (note or "").strip()
    now = database.stamp(at)
    with database.transaction() as connection:
        waiting = {line.id: line for line in unseen_lines(event_log.read_review_lines(connection))}
        marked = [waiting[event_id] for event_id in dict.fromkeys(event_ids) if event_id in waiting]
        for line in marked:
            event_log.append(connection, line.item_id, now, writer, EventKind.REVIEWED, {"event_id": line.id})
        if words:
            for item_id in dict.fromkeys(line.item_id for line in marked):
                event_log.append(connection, item_id, now, writer, EventKind.NOTED, {"decision": how, "note": words})
    notices = []
    for tab in dict.fromkeys(line.writer_id for line in marked):
        mine = [line for line in marked if line.writer_id == tab]
        name = one_line(label) or f"{local_day(mine[0].at) or mine[0].at[:10]} の {len({line.item_id for line in mine})} 件"
        if words or tells_empty:
            notices.append(Notice(kind, tab, mine[0].item_id, f"{name}{NOTE_BREAK}{words}" if words else name))
    return Looked(len(marked), tuple(notices))
