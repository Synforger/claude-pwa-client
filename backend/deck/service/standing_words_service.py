"""Brings the standing rows already in a book to the words they are made with now (`rules/permanent_names.py`): the title (and for
a project the deliverable) of the goal and the tab projects, and the goal's state, which is `provisional` (a tab never confirms
a goal). A row is found by its `permanent_key`, never by its title. Each change is a line added to the record of the row (the
record is only ever added to); a row already in the new words is left as it is, so a second run writes nothing. Called by
`doors/standing_words.py`.
"""
from __future__ import annotations

from backend.deck.rules import permanent_names as names
from backend.deck.store import event_log, item_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, State
from backend.deck.writer import Writer


def bring_to_new_words(database: DeckDatabase, writer: Writer, *, at: str | None = None) -> list[int]:
    """Rewrite the standing goal and the tab projects of the book to the words of now. → the numbers of the rows changed."""
    now = database.stamp(at)
    changed: list[int] = []
    with database.transaction() as connection:
        for row in item_rows.list_all(connection):
            words = names.words_of(row.permanent_key) if row.permanent_key else None
            if words is None:
                continue
            title, deliverable = words
            after = row.with_changes(title=title, **({"deliverable": deliverable} if deliverable is not None else {}),
                                     **({"state": State.PROVISIONAL} if row.permanent_key == names.DAILY_GOAL_KEY else {}), updated_at=now)
            if after == row.with_changes(updated_at=now):
                continue
            item_rows.replace(connection, after)
            for name in ("title", "deliverable"):
                if getattr(row, name) != getattr(after, name):
                    event_log.append(connection, row.id or 0, now, writer, EventKind.FIELDS_CHANGED,
                                    {name: {"from": getattr(row, name), "to": getattr(after, name)}})
            if row.state is not after.state:
                event_log.append(connection, row.id or 0, now, writer, EventKind.STATE_CHANGED,
                                {"from": row.state.value, "to": after.state.value})
            changed.append(row.id or 0)
    return changed
