"""Reads the tickets a tab holds as far as counting them needs: state, due day and the time of the last line a tab wrote.

No title and no text is read for these counts, so the guard judges no line (`ticket_held.py`, which shows them, runs the
guard's commands for every ticket and is far slower). The tickets of this machine come from the index and their files;
those of another machine from the list it gave the last time the patrol looked (`ticket_peer_count.last_list`, every
minute): a status never waits for the other machine, whose list took 1.85 s at the median and 6.36 s at the 95th percentile
over 60 calls, far longer than a status may wait. A machine the patrol has no list of yet, or whose last look got none, is
named and left out. The tickets that wait for the operator are counted from the same lists (`machine_lists`,
`operator_facts.py`). Used by `routes/tab_status.py`.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

from fastapi import HTTPException

from backend._common import config as _config
from backend.routes.agent_messages import allowed_for_peer
from backend.tab_status.status_view import AGED_STATES, TicketFacts
from backend.tickets import ticket_file, ticket_index, ticket_peer_count, ticket_places, ticket_view
from backend.tickets.ticket_index import CLOSED

logger = logging.getLogger(__name__)


class MachineList(NamedTuple):
    """Another machine the tab may talk to, and its list of tickets as it gave them on the patrol's last look; None when
    there is none."""
    name: str
    peer: dict
    rows: list | None


def machine_lists(tab: str) -> list[MachineList]:
    """Every machine the tab may talk to, with the list the patrol last got from it (= nothing is asked here)."""
    return [MachineList(name, peer, ticket_peer_count.last_list(name))
            for name, peer in _config.AGENT_MESSAGE_PEERS.items() if allowed_for_peer(peer, tab)]


async def read_ticket_facts(tab: str, machines: Sequence[MachineList] | None = None
                            ) -> tuple[list[TicketFacts], list[str]]:
    """The tickets the tab `tab` holds that are not closed, and the machines that have no list. Without `machines` they are
    read here (`machine_lists`)."""
    machines = machine_lists(tab) if machines is None else machines
    own = await _own(tab)
    listed = [_on_machine(machine, tab) for machine in machines]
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


def _on_machine(machine: MachineList, tab: str) -> list[TicketFacts] | None:
    """The tickets of the tab that the machine keeps, None when there is no list of it."""
    listed = machine.rows
    if listed is None:
        return None
    return [TicketFacts(str(row["status"]), _text(row.get("due")), _text(row.get("last_tab_at")))
            for row in listed if isinstance(row, dict) and row.get("holder") == tab
            and row.get("status") not in (None, CLOSED)]


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None
