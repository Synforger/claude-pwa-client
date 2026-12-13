"""Putting a new row into the file with the line of the record that says it was made: the checks a new row must pass, the
next position among its siblings, the two times, the id. Used by `service/item_service.py` and
`service/permanent_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.rules import approval_line
from backend.deck.rules.approval_line import writer_words
from backend.deck.rules.deadline_rules import deadline_problems, parent_date_problems
from backend.deck.rules.required_fields import entry_value_problems, item_problems
from backend.deck.store import event_log, item_rows
from backend.deck.vocabulary import CLOSED_STATES, EventKind
from backend.deck.writer import Writer


def checked_insert(connection: sqlite3.Connection, now: str, writer: Writer, item: Item, *, standing: bool = False) -> Item:
    """Add `item` at the end of its siblings if it may be made. `standing` lets a row carry a `permanent_key` (the standing
    rows of `permanent_service` do). Raises `Refused`. → the row as kept (with its id)."""
    above = item_rows.ancestors_of(connection, item.parent_id)
    parent = above[0] if above else None
    problems = [*item_problems(item, parent), *entry_value_problems(item), *deadline_problems(None, item, writer),
                *parent_date_problems(None, item, above), *approval_line.due_range_problems(None, item, above, writer),
                *approval_line.create_problems(item, writer, standing=standing)]
    if item.state in CLOSED_STATES:
        problems.append("create_state_not_allowed")
    if item.permanent_key is not None and not standing:
        problems.append("permanent_key_not_allowed")
    if item.needs_human and item.answer and not writer.is_human:
        problems.append("human_answer_required")
    if problems:
        raise Refused(list(dict.fromkeys(problems)))
    return insert_with_record(connection, now, writer, item, review=approval_line.create_is_reviewed(item, writer, standing=standing))


def insert_with_record(connection: sqlite3.Connection, now: str, writer: Writer, item: Item, *, review: bool = False) -> Item:
    """Add `item` without judging it. `review` marks the line of the record that says it was made, for the operator to be told. → the row as kept."""
    stored = item.with_changes(position=item_rows.next_position(connection, item.parent_id), created_at=now, updated_at=now)
    stored = stored.with_changes(id=item_rows.add(connection, stored))
    event_log.append(connection, stored.id or 0, now, writer, EventKind.CREATED,
                     {"level": stored.level.value, "title": stored.title, "parent_id": stored.parent_id, "state": stored.state.value,
                      **writer_words(writer), **({approval_line.REVIEW_KEY: True} if review else {})})
    return stored
