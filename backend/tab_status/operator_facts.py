"""Reads the tickets of every tab that wait for the operator, and finds out which of them the asking tab may read.

The tickets of this machine come from the index and their files; those of another machine from its list, and each one that
waits is then read as `tabs ticket show` reads it, so that machine judges its lines for the tab. This machine's guard is
asked once for each ticket (`ticket_checks.filter_for_reader`, as `show` asks it), about its title, its first line, the
question that waits and the name and tier of its holder together: one refused part hides the ticket. With no ticket waiting
nothing is run. The guard and the other machine are waited for a limited time, and a ticket not judged or not read by then
is counted as unknown. Used by `routes/tab_status.py`.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from typing import NamedTuple

from fastapi import HTTPException

from backend._common.state import sessions_meta
from backend.routes.agent_messages import HIDDEN_SENDER
from backend.tab_status.operator_view import OperatorTicket, holder_writer, waiting_since
from backend.tab_status.ticket_facts import MachineList
from backend.tickets import ticket_checks, ticket_entry, ticket_file, ticket_index, ticket_places, ticket_relay
from backend.tickets.ticket_index import WAITING_OPERATOR

logger = logging.getLogger(__name__)

#: What one run of the guard's read check took on the Mac (8 at the same time took twice as long)
GUARD_RUN_SEC = 0.2
#: How long the guard is waited for over all the tickets of this machine. It ends well before the command stops waiting for
#: the whole answer, so a stuck guard does not take the other lines with it
JUDGE_WAIT_SEC = GUARD_RUN_SEC * 25
#: How long another machine is waited for to show one ticket (= it runs its own guard on each line first)
SHOW_WAIT_SEC = GUARD_RUN_SEC * 15


class _Found(NamedTuple):
    """One waiting ticket as read, before this machine's guard is asked. `shown` is what the guard is to judge, None when
    there is nothing to ask it: the ticket could not be read, or (`refused`) the other machine did not let the tab read it."""
    ticket: str
    asked_at: str | None = None
    holder: str = ""
    shown: dict | None = None
    refused: bool = False


async def read_operator_tickets(tab: str, machines: Sequence[MachineList]) -> tuple[list[OperatorTicket], list[str]]:
    """The tickets that wait for the operator, on this machine and on `machines` (`ticket_facts.ask_machines`), as the tab
    `tab` may know them, and the machines that gave no list."""
    own, *listed = await asyncio.gather(_own(), *(_on_machine(machine, tab) for machine in machines))
    unanswered = [machine.name for machine, found in zip(machines, listed) if found is None]
    found = [*own, *(item for items in listed if items is not None for item in items)]
    return await _judge(tab, found), unanswered


def _to_judge(ticket: str, first: dict, asked: dict, name: str, tier: str) -> _Found:
    """A ticket that was read, with the one text the guard judges for it."""
    text = "\n\n".join(str(part) for part in (first.get("text"), asked.get("text"), name, tier) if part)
    return _Found(ticket, str(asked.get("at", "")), name, {"title": first.get("title"), "text": text})


def _holder_of(holder: str, entries: list[dict]) -> tuple[str, str]:
    """The holder's name and tier: as this machine has them for a tab it knows, else as the ticket's lines do."""
    meta = sessions_meta.get(holder)
    return (meta.title, meta.tier or "") if meta else holder_writer(holder, entries)


async def _own() -> list[_Found]:
    waiting = [(ticket, row) for ticket, row in sorted(ticket_index.rows().items()) if row.status == WAITING_OPERATOR]
    found = []
    for ticket, row in waiting:
        try:
            folder = await ticket_places.folder_for(row.place_key)
        except HTTPException as error:
            logger.info("operator ticket %s not read: %s", ticket, error.detail)
            found.append(_Found(ticket))
            continue
        entries = await asyncio.to_thread(ticket_file.read, folder, ticket)
        asked = waiting_since(entries)
        if asked is None:
            found.append(_Found(ticket))
            continue
        found.append(_to_judge(ticket, entries[0], asked, *_holder_of(row.holder, entries)))
    return found


async def _on_machine(machine: MachineList, tab: str) -> list[_Found] | None:
    """The waiting tickets the machine keeps, None when it gave no list in time."""
    rows = await machine.rows
    if rows is None:
        return None
    home = ticket_relay.Home(machine.name, machine.peer)
    return list(await asyncio.gather(*(
        _shown(home, tab, row["id"], str(row.get("holder") or "")) for row in rows
        if isinstance(row, dict) and row.get("status") == WAITING_OPERATOR and isinstance(row.get("id"), str))))


async def _shown(home: ticket_relay.Home, tab: str, ticket: str, holder: str) -> _Found:
    """One waiting ticket of the other machine, as it shows it to the tab."""
    try:
        answer = await asyncio.wait_for(ticket_relay.show(home, tab, ticket), SHOW_WAIT_SEC)
    except (asyncio.TimeoutError, HTTPException) as error:
        logger.info("operator ticket %s of %s not read: %r", ticket, home.name, error)
        return _Found(ticket)
    entries = [entry for entry in answer.get("entries") or [] if isinstance(entry, dict)]
    asked = waiting_since(entries)
    if asked is None:
        return _Found(ticket)
    first = entries[0]
    name, tier = _holder_of(holder, entries)
    if first.get(ticket_entry.HIDDEN) or asked.get(ticket_entry.HIDDEN) or name == HIDDEN_SENDER:
        return _Found(ticket, refused=True)
    if holder.startswith(f"{home.name}:") and name != holder:
        name = f"{name} @{home.name}"
    return _to_judge(ticket, first, asked, name, tier)


async def _judge(tab: str, found: Sequence[_Found]) -> list[OperatorTicket]:
    """Each ticket with whether the tab may read it. A guard that cannot be asked (no check where one is required, or no
    answer in time) leaves every ticket it was to judge unknown; a run that fails counts as not allowed, as for `show`."""
    asked = [item for item in found if item.shown is not None]
    readable: dict[str, bool] = {}
    if asked:
        try:
            lines = await asyncio.wait_for(ticket_checks.filter_for_reader(tab, [item.shown for item in asked]),
                                           JUDGE_WAIT_SEC)
            readable = {item.ticket: not line.get(ticket_entry.HIDDEN) for item, line in zip(asked, lines)}
        except (asyncio.TimeoutError, HTTPException) as error:
            logger.info("operator tickets for %s not judged: %r", tab, error)
    judged = []
    for item in found:
        may = False if item.refused else readable.get(item.ticket)
        judged.append(OperatorTicket(item.ticket, may, item.asked_at, item.holder) if may
                      else OperatorTicket(item.ticket, may))
    return judged
