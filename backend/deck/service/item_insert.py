"""Putting a new row into the file with the line of the record that says it was made: the checks a new row must pass, the
next position among its siblings, the two times, the id. Used by `service/item_service.py` and
`service/proposal_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.item import ESTIMATE_FIELDS, Item
from backend.deck.refused import Refused
from backend.deck.rules import approval_line
from backend.deck.rules.approval_line import writer_words
from backend.deck.rules.deadline_rules import deadline_problems, parent_date_problems
from backend.deck.rules.confirm_rules import confirm_problems
from backend.deck.rules.required_fields import entry_value_problems, given_owner_problems, given_parent_problems, item_problems
from backend.deck.rules.why_end_rules import write_problems
from backend.deck.service.estimate_rollup_service import roll_up_from
from backend.deck.service.follow_targets import follow_target_problems
from backend.deck.store import event_log, item_rows
from backend.deck.store.deck_database import company_of
from backend.deck.vocabulary import CLOSED_STATES, EventKind, State
from backend.deck.writer import Writer


def checked_insert(connection: sqlite3.Connection, now: str, writer: Writer, item: Item, *, standing: bool = False,
                   from_outside_list: bool = False) -> Item:
    """Add `item` at the end of its siblings if it may be made. `standing` lets a row carry a `permanent_key` (the standing
    rows the sample builder of older books makes do). A provisional row a tab makes is asked for the fields it will be confirmed with
    (`confirm_problems`), except one moved from an outside list (`from_outside_list`: it has no recommendation or candidates yet), and
    a row the operator makes (the screen fills the fields in before confirming). Raises `Refused`. → the row as kept (with its id)."""
    above = item_rows.ancestors_of(connection, item.parent_id)
    parent = above[0] if above else None
    problems = [*item_problems(item, parent), *given_parent_problems(item, parent), *given_owner_problems(item), *entry_value_problems(item), *deadline_problems(None, item, writer),
                *parent_date_problems(None, item, above), *approval_line.due_range_problems(None, item, above, writer),
                *approval_line.create_problems(item, writer, standing=standing)]
    if item.state is State.PROVISIONAL and not writer.is_human and not from_outside_list:
        problems += confirm_problems(item, parent)
    if not from_outside_list and not writer.is_human:
        problems += write_problems(None, item, company_book=company_of(connection))
    problems += follow_target_problems(connection, None, item)
    if item.state in CLOSED_STATES:
        problems.append("create_state_not_allowed")
    if item.permanent_key is not None and not standing:
        problems.append("permanent_key_not_allowed")
    if item.needs_human and item.answer and not writer.is_human:
        problems.append("human_answer_required")
    if problems:
        raise Refused(list(dict.fromkeys(problems)))
    stored = insert_with_record(connection, now, writer, item)
    if any(getattr(stored, name) is not None for name in ESTIMATE_FIELDS):
        roll_up_from(connection, now, writer, stored.parent_id)
    return stored


def insert_with_record(connection: sqlite3.Connection, now: str, writer: Writer, item: Item) -> Item:
    """Add `item` without judging it. → the row as kept."""
    stored = item.with_changes(position=item_rows.next_position(connection, item.parent_id), created_at=now, updated_at=now)
    stored = stored.with_changes(id=item_rows.add(connection, stored))
    event_log.append(connection, stored.id or 0, now, writer, EventKind.CREATED,
                     {"level": stored.level.value, "title": stored.title, "parent_id": stored.parent_id, "state": stored.state.value,
                      **writer_words(writer)})
    return stored
