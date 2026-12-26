"""Tie two rows with a line (a dependency, a relation, a duplicate, a milestone line, a theme line), or cut it. A dependency, a theme line or a milestone line that would close a loop is
refused; a wait on another Deck file is a line with that file's name and no title. Cutting a dependency
that was the last wait of a row names the tab to tell. Called by the HTTP and command mouths.
"""
from __future__ import annotations

import sqlite3

from backend.deck.link import Link
from backend.deck.notice import Notice
from backend.deck.refused import Refused
from backend.deck.rules.link_rules import link_problems
from backend.deck.rules.notices import unblocked_notice
from backend.deck.service.milestone_question_service import refresh_within
from backend.deck.store import event_log, item_rows, link_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, LinkKind
from backend.deck.writer import Writer


def add_link(database: DeckDatabase, writer: Writer, item_id: int, kind: LinkKind | str, other_id: int | None = None, *,
             external_db: str | None = None, at: str | None = None) -> Link:
    """Tie `item_id` to the row `other_id` (or to the Deck file named `external_db`). Tying the same two rows again gives
    back the line that is there."""
    now = database.stamp(at)
    with database.transaction() as connection:
        return add_within(connection, now, writer, item_id, LinkKind(kind), other_id, external_db)


def add_within(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, kind: LinkKind, other_id: int | None = None,
               external_db: str | None = None) -> Link:
    """`add_link` inside a transaction the caller holds (a wait draws its line in the same write)."""
    item = item_rows.get(connection, item_id)
    other = item_rows.get(connection, other_id) if other_id is not None else None
    if item is None or (other_id is not None and other is None):
        raise Refused(["not_found"])
    problems = link_problems(kind, item, other, external_db, link_rows.list_all(connection), item_rows.list_all(connection))
    if problems:
        raise Refused(problems)
    if (found := link_rows.find(connection, kind, item_id, other_id, external_db)) is not None:
        return found
    link = Link(kind, item_id, other_id, external_db, created_at=now)
    link = Link(kind, item_id, other_id, external_db, link_rows.add(connection, link), now)
    event_log.append(connection, item_id, now, writer, EventKind.LINK_ADDED,
                     {"kind": kind.value, "other_id": other_id, "external_db": external_db})
    if kind is LinkKind.MILESTONE:
        refresh_within(connection, now)
    return link


def remove_link(database: DeckDatabase, writer: Writer, link_id: int, *, at: str | None = None) -> tuple[Notice, ...]:
    """Cut a line. → the notice for the tab that held a row this line made wait, when the row waits for nothing now."""
    now = database.stamp(at)
    with database.transaction() as connection:
        link = link_rows.get(connection, link_id)
        if link is None:
            raise Refused(["not_found"])
        link_rows.remove(connection, link_id)
        event_log.append(connection, link.item_id, now, writer, EventKind.LINK_REMOVED,
                         {"kind": link.kind.value, "other_id": link.other_id, "external_db": link.external_db})
        if link.kind is LinkKind.MILESTONE:
            refresh_within(connection, now)
        if link.kind is not LinkKind.DEPENDS:
            return ()
        item = item_rows.get(connection, link.item_id)
        by_id = {row.id: row for row in item_rows.list_all(connection)}
        detail = by_id[link.other_id].title if link.other_id in by_id else (link.external_db or "")
        notice = unblocked_notice(item, link_rows.list_all(connection), by_id, detail) if item is not None else None
        return (notice,) if notice else ()
