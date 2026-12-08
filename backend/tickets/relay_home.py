"""The receiving end of a ticket's commands on the machine that keeps the ticket (= its home), called by the other machine's
backend through the doors under `/agent-messages/tickets` (`routes/tickets.py`; `ticket_relay.py` is the sending end).

Only a ticket kept outside every boundary is given to the other machine, whatever the command: its lines were judged for a
reader that has read nothing, and a ticket inside a boundary never leaves the machine that has the boundary
(`403 ticket_inside_boundary`). A line the other machine's tab adds is written as `<machine>:<tab>` / `<title> @<machine>`
with no tier, and judged as the addition of a reader that has read no boundary. A line of the operator's own words is not
given: the other machine reads its kind and time only. Tabs are named as the other machine reads them (`seen_from`).
An addition of the other machine's tab that the check refuses holds back its `close` here and its `pass`
(`ticket_add_refusals.py`), as for a tab of this machine. The list of what a tab of the other machine holds (`held`)
gives each ticket as one line of that list, with only the title and the next step judged.
"""
from __future__ import annotations

import asyncio
import logging
import time

from backend._common import config as _config
from backend._common import paths
from backend._common.errors import raise_error
from backend.message_guards.sender_gate import refuse_unlisted_sender
from backend.routes.agent_messages import (
    NOT_SENT_CODE,
    NOT_SENT_MESSAGE,
    allowed_for_peer,
    check,
    deliver_or_keep,
    failing_as,
    resolve_receiver,
    tab_reachable,
)
from backend.tickets import (relay_judgement, ticket_add_refusals, ticket_checks, ticket_decided, ticket_entry, ticket_file, ticket_held,
                             ticket_index, ticket_places, ticket_service, ticket_state, ticket_view)
from backend.tickets.ticket_entry import Writer
from backend.tickets.ticket_pass import notice_text, relayed_notice_envelope
from backend.tickets.ticket_index import CLOSED, IndexRow

logger = logging.getLogger(__name__)

#: The fields of a line that name a tab (= written as the other machine reads them)
_TAB_FIELDS = ("tab", "to", "from")


def _given_row(ticket: str, *, open_only: bool = False) -> IndexRow:
    """The ticket's row when it may be given to the other machine (= kept outside every boundary)."""
    row = ticket_service.row_of(ticket, open_only=open_only)
    if row.place_key != ticket_places.outside_key():
        raise_error(403, "ticket_inside_boundary", "その票は境界の中にあり、 別の機械の操作は受けません", id=ticket)
    return row


def _writer(peer_name: str, session: str, title: str) -> Writer:
    tab, tab_title = relay_judgement.writer_name(peer_name, session, title)
    return Writer(tab, tab_title, "")


async def add(peer_name: str, ticket: str, session: str, title: str, text: str, *, waiting: bool = False,
              due: str | None = None, decided: bool = False) -> dict:
    """The other machine's tab `session` (named `title`) adds `text` to the ticket, which `waiting` sets aside and `due` gives a
    day (`ticket_state.after_add`, as for a tab here). `decided` says the line is a decision (= its first paragraph must be
    three lines, as for a tab here). The text is judged as the addition of a reader that has read no boundary.
    → `{ok, id, status}`."""
    if decided:
        ticket_decided.refuse_unless_shape(text)
    row = _given_row(ticket, open_only=True)
    folder = await ticket_places.folder_for(row.place_key)
    tab = relay_judgement.tab_of(peer_name, session)
    with ticket_add_refusals.remembering(ticket, tab):
        await ticket_checks.check_write(folder, text)
    extra = {**({"waiting": True} if waiting else {}), **({"due": due} if due else {}), **({"decided": True} if decided else {})}
    entry = ticket_entry.make_entry(ticket_entry.ADDED, _writer(peer_name, session, title), text, at=ticket_service.now(), **extra)
    row = await asyncio.to_thread(ticket_service.write_entry, ticket, folder, entry,
                                  ticket_state.after_add(waiting=waiting, due=due))
    ticket_add_refusals.remove(ticket, tab)
    logger.info("ticket relayed in: op=add id=%s from=%s:%s", ticket, peer_name, session)
    return {"ok": True, "id": ticket, "status": row.status}


async def close(peer_name: str, ticket: str, session: str, title: str, text: str) -> dict:
    """The other machine's tab closes the ticket, with a last word when there is one. → `{ok, id, status}`."""
    row = _given_row(ticket, open_only=True)
    ticket_add_refusals.refuse_while_remembered(ticket, relay_judgement.tab_of(peer_name, session), "close")
    folder = await ticket_places.folder_for(row.place_key)
    if text.strip():
        await ticket_checks.check_write(folder, text)
    entry = ticket_entry.make_entry(ticket_entry.CLOSED, _writer(peer_name, session, title), text, at=ticket_service.now())
    row = await asyncio.to_thread(ticket_service.write_entry, ticket, folder, entry, {"status": CLOSED, "wants": None})
    await ticket_service.add_tally(ticket, folder)
    logger.info("ticket relayed in: op=close id=%s from=%s:%s", ticket, peer_name, session)
    return {"ok": True, "id": ticket, "status": row.status}


def _entry_seen_from(entry: dict, peer_name: str) -> dict:
    """The line with the tabs it names written as the other machine reads them."""
    own = _config.MACHINE_NAME
    return {key: (relay_judgement.seen_from(value, own, peer_name) if key in _TAB_FIELDS and isinstance(value, str) else value)
            for key, value in entry.items()}


async def show(peer_name: str, ticket: str, reader: str) -> dict:
    """The ticket as the other machine's tab `reader` may read it: each line judged as a message to that tab (= a tab of
    another machine has read nothing here), the operator's own words withheld. → what `tabs ticket show` prints, as the
    other machine reads it."""
    row = _given_row(ticket)
    folder = await ticket_places.folder_for(row.place_key)
    given = _given(await asyncio.to_thread(ticket_file.read, folder, ticket))
    session = f"{peer_name}:{reader}"
    judged = await ticket_checks.hide_writers(session, await ticket_checks.filter_for_session(session, given))
    own = _config.MACHINE_NAME
    logger.info("ticket relayed in: op=show id=%s from=%s:%s", ticket, peer_name, reader)
    return {"ok": True, "id": ticket, "status": row.status, "wants": row.wants, "home": own,
            "holder": relay_judgement.seen_from(row.holder, own, peer_name),
            "opener": relay_judgement.seen_from(row.opener, own, peer_name), "place_outside": True,
            "entries": [_entry_seen_from(entry, peer_name) for entry in judged]}


def _given(entries: list[dict]) -> list[dict]:
    """The lines as they may leave this machine: a line of the operator's own words is given as its kind and time only."""
    return [ticket_entry.withheld(entry) if entry.get("kind") in relay_judgement.OPERATOR_KINDS else entry for entry in entries]


async def held(peer_name: str, reader: str, since: str | None) -> dict:
    """The tickets kept here outside every boundary that the other machine's tab `reader` holds and that are not closed, each as
    one line of that tab's list (`tabs ticket mine` there): its title and its next step judged for `<machine>:<reader>` (= only
    the 2 lines the list shows, as for a tab here: `ticket_held.heading`), the time a tab last wrote a line, and whether `reader`
    wrote one at or after `since` (None without it). No other line and no writer leaves the machine. Newest first, as
    `list_tickets` orders them. → `{ok, home, tickets: [{id, status, origin, opener, due, title, next, last_at,
    written_since}]}`."""
    own = _config.MACHINE_NAME
    rows = [(ticket, row) for ticket, row in ticket_index.rows().items()
            if row.place_key == ticket_places.outside_key() and row.status != CLOSED
            and relay_judgement.seen_from(row.holder, own, peer_name) == reader]
    gate = asyncio.Semaphore(ticket_held.HELD_PARALLEL)
    lines = await asyncio.gather(*(ticket_held.within(gate, _held_line(peer_name, reader, since, ticket, row))
                                   for ticket, row in rows))
    logger.info("ticket relayed in: op=held id=- from=%s:%s count=%d", peer_name, reader, len(lines))
    ordered = sorted(lines, key=lambda line: (line[0], line[1]["id"]), reverse=True)
    return {"ok": True, "home": own, "tickets": [item for _opened_at, item in ordered]}


async def _held_line(peer_name: str, reader: str, since: str | None, ticket: str, row: IndexRow) -> tuple[str, dict]:
    """One ticket of `held`, with the time it was opened to order it by."""
    raw = await asyncio.to_thread(ticket_file.read, paths.TICKETS_DIR, ticket)
    entries = [_entry_seen_from(entry, peer_name) for entry in _given(raw)]
    title, step = await ticket_held.heading(f"{peer_name}:{reader}", entries)
    opened_at = str(entries[0].get("at") or "") if entries else ""
    return opened_at, {"id": ticket, "status": row.status, "origin": row.origin,
                       "opener": relay_judgement.seen_from(row.opener, _config.MACHINE_NAME, peer_name), "due": row.due,
                       "title": title, "next": step, "last_at": ticket_view.last_tab_time(entries),
                       "written_since": ticket_view.written_since(entries, reader, since)}


async def list_tickets(peer_name: str) -> dict:
    """The tickets kept outside every boundary, for the other machine's screen and its tabs' lists: their id, state, who holds and
    asked first, when they were opened, where they came from (`origin`), their due day and the time a tab last wrote a line
    (`last_tab_at`, which the marks of age count from). No title (= a title is content, and the lines are read through `show`); a ticket inside a boundary
    is not named at all."""
    own = _config.MACHINE_NAME
    started = time.perf_counter()
    rows = ticket_index.rows()
    tickets = []
    for ticket, row in rows.items():
        if row.place_key != ticket_places.outside_key():
            continue
        entries = await asyncio.to_thread(ticket_file.read, paths.TICKETS_DIR, ticket)
        first = next(iter(entries), {})
        tickets.append({"id": ticket, "opened_at": first.get("at"), "status": row.status, "wants": row.wants,
                        "holder": relay_judgement.seen_from(row.holder, own, peer_name),
                        "opener": relay_judgement.seen_from(row.opener, own, peer_name), "origin": row.origin, "due": row.due,
                        "last_tab_at": ticket_view.last_tab_time(entries)})
    logger.info("ticket relayed in: op=list id=- from=%s rows=%d outside=%d total_s=%.2f", peer_name, len(rows), len(tickets),
                time.perf_counter() - started)
    return {"ok": True, "home": own, "tickets": sorted(tickets, key=lambda item: (item["opened_at"] or "", item["id"]), reverse=True)}



async def notify(peer_name: str, peer: dict, ticket: str, to: str, from_machine: str, from_session: str, from_title: str) -> dict:
    """Type the one line that tells the tab `to` (= its id or name on this machine) that `ticket`, kept on the other machine,
    was handed to it. The tab that handed it is on `from_machine`, which is this machine or the one that calls (= any other is
    refused). The name is turned into an id here, where the tab lives, and the line goes through this machine's own check
    like any message from the other machine. → `{ok, to, kept?}`, `to` being the tab's id."""
    sender_machine = relay_judgement.machine_of_party(from_machine, _config.MACHINE_NAME, peer_name)
    if sender_machine == relay_judgement.THIRD:
        raise_error(409, "ticket_to_third_machine", "票は、 この 2 台の機械のタブからだけ渡せます", to=from_machine)
    with failing_as(NOT_SENT_CODE, NOT_SENT_MESSAGE):
        receiver = resolve_receiver(to)
        if not allowed_for_peer(peer, receiver):
            raise_error(403, "agent_message_peer_not_allowed", f"宛先のタブは {peer_name} の機械と連絡できません", peer=peer_name)
        refuse_unlisted_sender(receiver, from_session, machine=sender_machine)
        if not await tab_reachable(receiver):
            raise_error(409, "agent_message_receiver_not_running", "宛先のタブで claude が動いておらず、 起動できません")
        await check(receiver, notice_text(ticket))
        message = relayed_notice_envelope(from_machine, from_title, from_session, ticket)
    result = await deliver_or_keep(receiver, message)
    logger.info("ticket relayed in: op=notify id=%s from=%s:%s", ticket, from_machine, from_session)
    answer = {"ok": True, "to": receiver}
    return {**answer, "kept": True} if result.get("kept") else answer
