"""What the read doors of the tickets do (`show`, `list_tickets`), and what the move of the open tickets into Deck rows needs
(`write_entry`, `add_tally`, `now`): a ticket is read from its file (`ticket_file.py`) and its row of the index (`ticket_index.py`),
and a line is written together with the row under the ticket's lock. Called by `routes/tickets.py` and
`deck/doors/ticket_mover.py`.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException

from backend._common.errors import raise_error
from backend.tickets import ticket_checks, ticket_file, ticket_headline, ticket_index, ticket_places, ticket_tally_line, ticket_view
from backend.tickets.ticket_index import CLOSED, IndexRow

logger = logging.getLogger(__name__)

#: What a change of a ticket's row is: fields of `IndexRow`, or a function that works them out from the row as it is under the lock
Change = dict | Callable[[IndexRow], dict]


def now() -> str:
    """The time of a line: ISO in UTC with milliseconds, so that lines sort by it as text."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def row_of(ticket: str, *, open_only: bool = False) -> IndexRow:
    """The index's row of a ticket. `ticket_unknown` when there is none; `ticket_closed` when `open_only` and it is closed."""
    row = ticket_index.get(ticket)
    if row is None:
        raise_error(404, "ticket_unknown", f"その id の票がありません: {ticket}", id=ticket)
    if open_only and row.status == CLOSED:
        raise_error(409, "ticket_closed", f"その票は閉じています。 書き足せません: {ticket}", id=ticket)
    return row


def write_entry(ticket: str, folder: Path, entry: dict, change: Change | None = None) -> IndexRow:
    """Add a line and, with it, change the ticket's row (`change` = fields of `IndexRow`, or a function that gives them from
    the row as it is under the lock). A ticket that closed since the caller looked is refused here, which is
    the check that counts (= the lock is held). → the row after the change."""
    with ticket_file.lock_for(ticket), ticket_index.locked():
        row = row_of(ticket, open_only=True)
        ticket_file.append(folder, ticket, entry)
        fields = change(row) if callable(change) else change
        if fields:
            row = row._replace(**fields)
            ticket_index.put(ticket, row)
    return row


def record(ticket: str, folder: Path, entry: dict) -> None:
    """Add a line the client writes about the ticket. It changes no row and is let onto a closed ticket (= the tally line)."""
    with ticket_file.lock_for(ticket):
        ticket_file.append(folder, ticket, entry)


async def add_tally(ticket: str, folder: Path) -> None:
    """Add how long a ticket just closed took and what it cost (`ticket_tally_line.py`). The ticket is closed already, so
    a failure is logged and nothing else."""
    def write() -> None:
        if (entry := ticket_tally_line.line_of(ticket_file.read(folder, ticket), now())) is not None:
            record(ticket, folder, entry)

    try:
        await asyncio.to_thread(write)
    except Exception:
        logger.warning("ticket %s closed without its tally", ticket, exc_info=True)


async def show(reader: str, ticket: str) -> dict:
    """The ticket as the tab `reader` may read it: every line by time, the ones the guard does not let it read replaced."""
    row = row_of(ticket)
    folder = await ticket_places.folder_for(row.place_key)
    raw = await asyncio.to_thread(ticket_file.read, folder, ticket)
    entries = await ticket_checks.filter_for_reader(reader, raw)
    entries = await ticket_checks.hide_writers(ticket_checks.session_of(reader), entries)
    return {"ok": True, "id": ticket, "status": row.status, "wants": row.wants, "holder": row.holder,
            "opener": row.opener, "place_outside": row.place_key == ticket_places.outside_key(), "entries": entries}


async def list_tickets() -> dict:
    """Every ticket with its title, read as the operator reads them (= every line, none judged). A ticket whose place is not
    known has no title. Each one carries the time of its last line (`last_at`), where it came from (`origin`), the day it is due
    (`due`), the marks that say it needs another look (`marks`, `ticket_view.marks`) and what the head of the ticket says, in
    one line (`next`, `ticket_headline.headline`)."""
    summaries = []
    today, moment = datetime.now().date(), datetime.now(timezone.utc)
    for ticket, row in ticket_index.rows().items():
        entries: list[dict] = []
        try:
            folder = await ticket_places.folder_for(row.place_key)
            entries = await asyncio.to_thread(ticket_file.read, folder, ticket)
        except HTTPException as error:
            # the list still shows the ticket, without its title, when its place cannot be found now
            logger.info("ticket %s listed without its title: %s", ticket, error.detail)
        first = entries[0] if entries else {}
        summaries.append({"id": ticket, "title": first.get("title"), "opened_at": first.get("at"), "status": row.status,
                          "wants": row.wants, "holder": row.holder, "opener": row.opener,
                          "place_outside": row.place_key == ticket_places.outside_key(),
                          "last_at": ticket_view.last_at(entries),
                          "origin": row.origin, "due": row.due,
                          "marks": ticket_view.marks(row.status, row.due, ticket_view.last_tab_time(entries), today, moment),
                          "next": ticket_headline.headline(entries, row.status)})
    return {"ok": True, "tickets": sorted(summaries, key=lambda s: (s["opened_at"] or "", s["id"]), reverse=True)}
