"""Moves the tickets that are not closed into Deck rows, once, when the backend starts. It runs only with the setting
`deck_move_tickets_on_start` on and only until the marker file `deck_tickets_moved.json` is in the data folder, the way a
database migration runs at a deploy: every open ticket becomes one row in the default book of its holder's tier (the tab that
holds it, else the one that opened it), the client closes the ticket with "Deck #<book>#<n> へ移した", and the marker is placed
last, when no ticket is left open. A run that stops half way goes on at the next start: a row has the key `ticket:<id>`, so a
ticket whose row is there already is only closed. The log holds ids and counts, never a title or a word of a ticket.
Called by `main.py` (`move_on_start`).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException

from backend._common import config as _config
from backend._common import paths
from backend._common.state import sessions_meta
from backend._internal.stop_signal import BackendStopping
from backend.deck.doors import deck_wake
from backend.deck.doors.book_access import default_book_name
from backend.deck.doors.caller import caller_of
from backend.deck.doors.open_books import database_of
from backend.deck.doors.tier_id import standing_name
from backend.deck.doors.write_check import check_write
from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.rules.judged_text import judged_text
from backend.deck.rules import permanent_names
from backend.deck.service import item_service, read_service
from backend.deck.store import item_rows
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.ticket_move import (CREATED, EXISTED, LEFT, SOURCE_NAME, TicketMove, counts_of, draft_of, facts_of, moved_words,
                                      summary_of)
from backend.deck.ticket_move.ticket_facts import WAITING_OPERATOR
from backend.deck.vocabulary import CLOSED_STATES, WriterKind
from backend.deck.writer import Writer
from backend.tickets import ticket_entry, ticket_file, ticket_index, ticket_places, ticket_service
from backend.tickets.ticket_index import CLOSED

logger = logging.getLogger(__name__)

CONFIG_KEY = "deck_move_tickets_on_start"
MARKER_NAME = "deck_tickets_moved.json"
#: Who the record of a row made here names: the client itself, not a tab
CLIENT_WRITER = Writer(WriterKind.TAB, "client")
#: A holder written `<machine>:<tab>` is a tab of the other machine, which moves the tickets it keeps by itself
OTHER_MACHINE_MARK = ":"


class _Left(Exception):
    """A ticket that stays open; `reason` is the code the log names."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def is_wanted() -> bool:
    """Whether the setting asks for the move (it is off unless the configuration says `true`)."""
    return _config.get_config().get(CONFIG_KEY) is True


def marker_path() -> Path:
    return paths.DATA_DIR / MARKER_NAME


async def move_on_start(after: asyncio.Task | None = None) -> None:
    """The move as the backend's start runs it, beside the other work: nothing when the setting is off or the marker is there.
    `after` is a task to wait for first (the move of tickets between places, which must have finished). A failure is logged by
    its kind and the backend goes on; a stop in the middle is no failure: the next start goes on."""
    if not is_wanted() or marker_path().is_file():
        return
    try:
        if after is not None:
            await asyncio.wait({after})
        moves = await move_open_tickets()
        logger.log(logging.WARNING if counts_of(moves).left else logging.INFO, "ticket move: %s", summary_of(moves))
        if not counts_of(moves).left:
            await asyncio.to_thread(_place_marker, moves)
    except BackendStopping:
        logger.info("ticket move: the backend is stopping; the next start goes on")
    except Exception as error:
        logger.error("ticket move failed: %s", type(error).__name__)


async def move_open_tickets() -> list[TicketMove]:
    """Move every ticket that is not closed, oldest id first. → what happened to each."""
    existing = await asyncio.to_thread(_rows_of_tickets)
    moves = []
    for ticket, row in sorted(ticket_index.rows().items()):
        if row.status != CLOSED:
            moves.append(await _move_one(ticket, row, existing))
    return moves


def _rows_of_tickets() -> dict[str, tuple[str, int]]:
    """The rows an earlier run made, by ticket: (book, row number), over every declared book."""
    found: dict[str, tuple[str, int]] = {}
    for book in read_declarations().books:
        for item in read_service.list_items(database_of(book)):
            if item.source_name == SOURCE_NAME and item.source_id:
                found[item.source_id] = (book.name, item.id or 0)
    return found


async def _move_one(ticket: str, row: ticket_index.IndexRow, existing: dict[str, tuple[str, int]]) -> TicketMove:
    """Make the row of one ticket (when it has none) and close the ticket. A ticket that cannot be moved stays open."""
    try:
        folder = await ticket_places.folder_for(row.place_key)
        result = EXISTED if ticket in existing else CREATED
        book, number = existing[ticket] if result == EXISTED else await _make_row(ticket, row, folder)
        await _close(ticket, folder, moved_words(book, number))
        return TicketMove(ticket, result, book, number)
    except _Left as left:
        return TicketMove(ticket, LEFT, reason=left.reason)
    except HTTPException as error:
        detail = error.detail
        return TicketMove(ticket, LEFT, reason=detail["code"] if isinstance(detail, dict) and detail.get("code") else f"http_{error.status_code}")
    except Refused as refused:
        return TicketMove(ticket, LEFT, reason="refused:" + ",".join(refused.codes))
    except BackendStopping:
        raise
    except Exception as error:
        return TicketMove(ticket, LEFT, reason=type(error).__name__)


async def _make_row(ticket: str, row: ticket_index.IndexRow, folder: Path) -> tuple[str, int]:
    """Make the row of `ticket` in the default book of its owner's tier. → (book, row number)."""
    owner = _owner_of(row)
    caller = caller_of(owner)
    book = read_declarations().find(default_book_name(caller))
    if book is None:
        raise _Left("no_book")
    database = await asyncio.to_thread(database_of, book)
    standing = await asyncio.to_thread(_standing_rows_of, database, standing_name(caller.tier_id))
    if row.status == WAITING_OPERATOR and standing[1] is None:
        raise _Left("no_waiting_task")
    if row.status != WAITING_OPERATOR and standing[0] is None:
        raise _Left("no_project")
    entries = await asyncio.to_thread(ticket_file.read, folder, ticket)
    facts = facts_of({"id": ticket, "status": row.status, "due": row.due}, entries)
    draft = draft_of(facts, tier_id=caller.tier_id, owner_tab=owner, project_id=standing[0], waiting_task_id=standing[1])
    await check_write(book.place, judged_text(draft.fields, parties=database.parties))
    made = await asyncio.to_thread(item_service.upsert_by_source, database, CLIENT_WRITER, SOURCE_NAME, ticket, draft.fields)
    deck_wake.changed(book.name)
    return book.name, made.item.id or 0


def _standing_rows_of(database: DeckDatabase, tab_name: str) -> tuple[int | None, int | None]:
    """The numbers of the standing project and waiting task of the tab that a book made before still holds and that are still open
    (none for a tab that has none, or whose standing rows were closed: Deck makes no such row now, so its tickets stay open: a task needs a
    project above it, and a closed row is never a parent)."""
    with database.reading() as connection:
        project = item_rows.find_by_permanent_key(connection, permanent_names.tab_project_key(tab_name))
        waiting = item_rows.find_by_permanent_key(connection, permanent_names.waiting_task_key(tab_name))
    return _open_number(project), _open_number(waiting)


def _open_number(row: Item | None) -> int | None:
    return row.id if row is not None and row.state not in CLOSED_STATES else None


def _owner_of(row: ticket_index.IndexRow) -> str:
    """The tab whose tier takes the ticket: the one that holds it, else the one that opened it, when this machine knows it."""
    for tab in (row.holder, row.opener):
        if tab and OTHER_MACHINE_MARK not in tab and tab in sessions_meta:
            return tab
    raise _Left("no_owner")


async def _close(ticket: str, folder: Path, words: str) -> None:
    """Close the ticket as the client, with `words` as its last word."""
    entry = ticket_entry.make_entry(ticket_entry.CLOSED, ticket_entry.CLIENT_WRITER, words, at=ticket_service.now())
    await asyncio.to_thread(ticket_service.write_entry, ticket, folder, entry, {"status": CLOSED, "wants": None})
    await ticket_service.add_tally(ticket, folder)


def _place_marker(moves: list[TicketMove]) -> None:
    """Write the marker (through a file of its own and a rename, so a reader never sees half of it)."""
    counts = counts_of(moves)
    path = marker_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    scratch.write_text(json.dumps({"moved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "created": counts.created,
                                   "existed": counts.existed}, indent=1), encoding="utf-8")
    os.replace(scratch, path)
