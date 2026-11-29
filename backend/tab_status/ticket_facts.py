"""Reads the tickets a tab holds as far as counting them needs: state, due day and the time of the last line a tab wrote.

No title and no text is read for these counts, so the guard judges no line (`ticket_held.py`, which shows them, runs the
guard's commands for every ticket and is far slower). The tickets of this machine come from the index and their files;
those of another machine from its list, waited for at most `PEER_WAIT_SEC` (= a machine that does not answer in time is
named and left out). One answer asks each machine for its list once (`ask_machines`), which the tickets that wait for the
operator are counted from as well (`operator_facts.py`). Used by `routes/tab_status.py`.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

from fastapi import HTTPException

from backend._common import config as _config
from backend.peers.peer_call import TICKETS_PATH, call_peer
from backend.routes.agent_messages import allowed_for_peer
from backend.tab_status.status_view import AGED_STATES, TicketFacts
from backend.tickets import ticket_file, ticket_index, ticket_places, ticket_view
from backend.tickets.ticket_index import CLOSED

logger = logging.getLogger(__name__)

#: How long another machine's list is waited for. With no ticket waiting for the operator the whole answer is meant to come
#: within half a second, so this is far shorter than the wait of a listing that shows the tickets
#: (`peer_call.PEER_LIST_TIMEOUT_SEC`).
PEER_WAIT_SEC = 0.3


class MachineList(NamedTuple):
    """Another machine the tab may talk to, and its list of tickets on the way: the rows as it gave them, None when it gave
    none in time."""
    name: str
    peer: dict
    rows: asyncio.Task[list | None]


def ask_machines(tab: str) -> list[MachineList]:
    """Ask every machine the tab may talk to for its list of tickets (= the asking starts now)."""
    return [MachineList(name, peer, asyncio.ensure_future(_list_of(name, peer, tab)))
            for name, peer in _config.AGENT_MESSAGE_PEERS.items() if allowed_for_peer(peer, tab)]


async def read_ticket_facts(tab: str, machines: Sequence[MachineList] | None = None
                            ) -> tuple[list[TicketFacts], list[str]]:
    """The tickets the tab `tab` holds that are not closed, and the machines that did not answer. Without `machines` they
    are asked here."""
    machines = ask_machines(tab) if machines is None else machines
    own, *listed = await asyncio.gather(_own(tab), *(_on_machine(machine, tab) for machine in machines))
    unanswered = [machine.name for machine, facts in zip(machines, listed) if facts is None]
    return [*own, *(ticket for facts in listed if facts is not None for ticket in facts)], unanswered


async def _own(tab: str) -> list[TicketFacts]:
    held = [(ticket, row) for ticket, row in ticket_index.rows().items() if row.holder == tab and row.status != CLOSED]
    folders: dict[str, Path] = {}
    for key in {row.place_key for _ticket, row in held if row.status in AGED_STATES}:
        try:
            folders[key] = await ticket_places.folder_for(key)
        except HTTPException as error:
            # the ticket is still counted; only the age of its last line stays unknown
            logger.info("tab status of %s: a ticket place is not known: %s", tab, error.detail)

    def last_lines() -> list[TicketFacts]:
        found = []
        for ticket, row in held:
            folder = folders.get(row.place_key) if row.status in AGED_STATES else None
            entries = ticket_file.read(folder, ticket) if folder is not None else []
            found.append(TicketFacts(row.status, row.due, ticket_view.last_tab_time(entries) if entries else None))
        return found

    return await asyncio.to_thread(last_lines)


async def _list_of(name: str, peer: dict, tab: str) -> list | None:
    """The machine's list of tickets, None when it gave none in time."""
    try:
        reply = await asyncio.wait_for(call_peer(name, peer, TICKETS_PATH, timeout=PEER_WAIT_SEC), PEER_WAIT_SEC)
    except asyncio.TimeoutError:
        logger.info("tab status of %s: machine %s did not answer in %.1fs", tab, name, PEER_WAIT_SEC)
        return None
    listed = reply.body.get("tickets") if reply.status == 200 else None
    return listed if isinstance(listed, list) else None


async def _on_machine(machine: MachineList, tab: str) -> list[TicketFacts] | None:
    """The tickets of the tab that the machine keeps, None when it gave no list in time."""
    listed = await machine.rows
    if listed is None:
        return None
    return [TicketFacts(str(row["status"]), _text(row.get("due")), _text(row.get("last_tab_at")))
            for row in listed if isinstance(row, dict) and row.get("holder") == tab
            and row.get("status") not in (None, CLOSED)]


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None
