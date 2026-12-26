"""Judge the wait a write puts a row into (`rules/wait_lines.py`) inside the transaction of the write, after its lines are drawn, and keep in the record
why a wait with no line has none. Used by `service/item_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.rules.required_fields import is_blank
from backend.deck.rules.wait_lines import wait_line_problems
from backend.deck.store import event_log, item_rows, link_rows
from backend.deck.store.deck_database import book_name_of
from backend.deck.vocabulary import EventKind, State
from backend.deck.wait_ask import WaitAsk
from backend.deck.writer import Writer

# The key of the line of the record that says why a wait has no line to a row.
NO_ROW_KEY = "wait_without_row"


def check_within(connection: sqlite3.Connection, now: str, writer: Writer, before: Item | None, after: Item, ask: WaitAsk) -> None:
    """Raise `Refused` for a wait that lacks a line; keep the reason given for having none."""
    if after.state is not State.WAITING and is_blank(after.waiting_on):
        return  # no wait at all: the book is not read for the writes that are none
    rows = {row.id: row for row in item_rows.list_all(connection)}
    problems = wait_line_problems(before, after, writer, rows, link_rows.list_all(connection), book=book_name_of(connection),
                                  waits_on_tab=ask.waits_on_tab, no_row=ask.no_row)
    if problems:
        raise Refused(problems)
    if not is_blank(ask.no_row):
        event_log.append(connection, after.id or 0, now, writer, EventKind.NOTED, {NO_ROW_KEY: (ask.no_row or "").strip()})
