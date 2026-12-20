"""The doors of the tickets (`docs/reference/tickets.md`). A ticket is a record that is only read now: `GET /tickets/held` (what
a tab holds, `tabs ticket mine`), `GET /tickets/relocate-stays` (what the start's move left for a person to decide,
`tabs ticket stays`), `GET /tickets/{ticket}` (`tabs ticket show`) and `GET /tickets` (the list). Every door that wrote
(opening, adding, handing on, asking the operator, taking the question back, the operator's answer and what reads or marks it, the
undoing of a decision, closing) answers `ticket_moved_to_deck` (`ticket_moved_to_deck.py`), naming what to use in Deck. The work is
`backend/tickets/`; this file reads the forms and checks the values. `tabs ticket` calls the local doors, and they answer calls
from this machine only.

A ticket kept on the other machine (= the machine named in its id) is read there: `show` goes to that machine's backend
(`ticket_relay.py`). The doors under `/agent-messages/tickets` are the receiving end on the machine that keeps the ticket: they
answer the configured other machine only, and are the same ones the other machine's backend calls (`relay_home.py`); the ones that
wrote refuse as the local ones do.

A stop of the backend ends the waits of the doors that read, and each answers `ticket_backend_stopping` (`ticket_stop.py`).
"""
from __future__ import annotations

import time

from fastapi import APIRouter, Form, Request

from backend._common.local_door import LOCAL_ONLY_MESSAGE, from_this_machine_or_its_screen, require_this_machine
from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.routes.agent_messages import require_peer
from backend.tickets import relay_home, relocate_memory, ticket_held, ticket_index, ticket_id, ticket_moved_to_deck, ticket_relay, ticket_service, ticket_view
from backend.tickets.ticket_stop import StopAnsweringRoute

router = APIRouter(route_class=StopAnsweringRoute)


def _from_this_machine(request: Request) -> None:
    require_this_machine(request, "ticket_local_only")


def _from_the_operators_screen(request: Request) -> None:
    """For the doors the operator's screen reached through `tailscale serve`."""
    if not from_this_machine_or_its_screen(request):
        raise_error(403, "ticket_local_only", LOCAL_ONLY_MESSAGE)


def _known_tab(tab_id: str) -> str:
    if tab_id not in sessions_meta:
        raise_error(400, "ticket_unknown_sender", f"タブが見つかりません: {tab_id}", sender=tab_id)
    return tab_id


def _known_ticket(ticket: str) -> str:
    if not ticket_id.is_ticket_id(ticket):
        raise_error(404, "ticket_unknown", f"その id の票がありません: {ticket}", id=ticket)
    return ticket


# --- the doors that wrote: each answers `ticket_moved_to_deck` before it reads anything of the request ---


@router.post("/tickets")
async def post_ticket(request: Request, sender: str = Form(..., alias="from")) -> dict:
    """Refused: opening a ticket moved to Deck (`ticket_moved_to_deck`, naming `tabs deck add`). The form's other fields are not
    read."""
    _from_this_machine(request)
    ticket_moved_to_deck.refuse("new")


@router.post("/tickets/{ticket}/entries")
async def post_entry(request: Request, ticket: str, sender: str = Form(..., alias="from")) -> dict:
    """Refused: adding to a ticket moved to Deck (`ticket_moved_to_deck`, naming `tabs deck set`). The form's other fields are not
    read."""
    _from_this_machine(request)
    ticket_moved_to_deck.refuse("add")


@router.post("/tickets/{ticket}/asks")
async def post_ask(request: Request, ticket: str, sender: str = Form(..., alias="from")) -> dict:
    """Refused: putting a question to the operator moved to Deck (`ticket_moved_to_deck`, naming `tabs deck ask`). The form's
    other fields are not read."""
    _from_this_machine(request)
    ticket_moved_to_deck.refuse("ask")


@router.post("/tickets/{ticket}/withdraw")
async def post_withdraw(request: Request, ticket: str, sender: str = Form(..., alias="from")) -> dict:
    """Refused: taking a question back moved to Deck (`ticket_moved_to_deck`, naming `tabs deck answer`). The form's other fields
    are not read."""
    _from_this_machine(request)
    ticket_moved_to_deck.refuse("withdraw")


@router.post("/tickets/{ticket}/answer")
async def post_answer(request: Request, ticket: str) -> dict:
    """Refused: the operator's answer moved to Deck (`ticket_moved_to_deck`, naming `tabs deck answer`). The body is not read."""
    _from_the_operators_screen(request)
    ticket_moved_to_deck.refuse("answer")


@router.get("/tickets/{ticket}/answer")
async def get_ticket_for_operator(request: Request, ticket: str) -> dict:
    """Refused as `POST /tickets/{ticket}/answer` is: the operator no longer reads a ticket to answer it."""
    _from_the_operators_screen(request)
    ticket_moved_to_deck.refuse("answer")


@router.post("/tickets/{ticket}/overturn")
async def post_overturn(request: Request, ticket: str) -> dict:
    """Refused: asking for a decision to be undone moved to Deck (`ticket_moved_to_deck`). The body is not read."""
    _from_the_operators_screen(request)
    ticket_moved_to_deck.refuse("overturn")


@router.post("/tickets/{ticket}/answer/holder")
async def post_holder(request: Request, ticket: str) -> dict:
    """Refused as `POST /tickets/{ticket}/answer` is. The body is not read."""
    _from_the_operators_screen(request)
    ticket_moved_to_deck.refuse("answer")


@router.post("/tickets/{ticket}/answer/seen")
async def post_seen(request: Request, ticket: str) -> dict:
    """Refused as `POST /tickets/{ticket}/answer` is."""
    _from_the_operators_screen(request)
    ticket_moved_to_deck.refuse("answer")


@router.post("/tickets/{ticket}/close")
async def post_close(request: Request, ticket: str, sender: str = Form(..., alias="from")) -> dict:
    """Refused: closing a ticket moved to Deck (`ticket_moved_to_deck`, naming `tabs deck done`). The form's other fields are not
    read."""
    _from_this_machine(request)
    ticket_moved_to_deck.refuse("close")


@router.post("/tickets/{ticket}/pass")
async def post_pass(request: Request, ticket: str, sender: str = Form(..., alias="from")) -> dict:
    """Refused: handing a ticket to a tab moved to Deck (`ticket_moved_to_deck`, naming `tabs deck add` and `tabs send`). The
    form's other fields are not read."""
    _from_this_machine(request)
    ticket_moved_to_deck.refuse("pass")


# --- the doors that read ---


@router.get("/tickets/held")
async def get_held(request: Request, tab: str, since: str | None = None) -> dict:
    """The tickets the tab `tab` holds that are not closed (`tabs ticket mine`), each with what the tab may read of it, its marks
    and whether the tab has written since `since` (= an ISO time; the start of the tab's conversation for `--unsettled`).
    Declared before `/tickets/{ticket}`, which would take `held` for an id."""
    _from_this_machine(request)
    if since is not None and ticket_view.parse_time(since) is None:
        raise_error(400, "ticket_bad_since", f"since は ISO の時刻で書いてください: {since}")
    return await ticket_held.held_by(_known_tab(tab), since)


@router.get("/tickets/relocate-stays")
async def get_relocate_stays(request: Request) -> dict:
    """The tickets the start's move left outside every boundary for a person to decide, by the code of the judgement, each
    with its status in the index (`tabs ticket stays`), and the time of the newest judgement. Read from what the move remembers; no judgement runs here.
    Declared before `/tickets/{ticket}`, which would take `relocate-stays` for an id."""
    _from_this_machine(request)
    rows, _problems = relocate_memory.load(time.time())
    return {"ok": True, "stays": relocate_memory.stays_of(rows, _index_status),
            "judged_at": relocate_memory.judged_at_of(rows)}


def _index_status(ticket: str) -> str | None:
    """The ticket's status in the index (`open`, `closed`), None when the index has no row of it."""
    row = ticket_index.get(ticket)
    return None if row is None else row.status


@router.get("/tickets/{ticket}")
async def get_ticket(request: Request, ticket: str, reader: str) -> dict:
    """The ticket as the tab `reader` may read it, every line by time (`tabs ticket show`)."""
    _from_this_machine(request)
    tab, known = _known_tab(reader), _known_ticket(ticket)
    if (home := ticket_relay.home_of(known)) is not None:
        return await ticket_relay.show(home, tab, known)
    return await ticket_service.show(tab, known)


@router.get("/tickets")
async def get_tickets(request: Request) -> dict:
    """Every ticket with its title and state, read as the operator reads them."""
    _from_this_machine(request)
    return await ticket_service.list_tickets()


# --- the receiving end: the other machine's backend calls these on the machine that keeps the ticket ---


@router.post("/agent-messages/tickets/{ticket}/entries")
async def post_relayed_entry(request: Request, ticket: str) -> dict:
    """Refused as `POST /tickets/{ticket}/entries` is: the other machine's tab can no longer add to a ticket kept here."""
    require_peer(request)
    ticket_moved_to_deck.refuse("add")


@router.post("/agent-messages/tickets/{ticket}/close")
async def post_relayed_close(request: Request, ticket: str) -> dict:
    """Refused as `POST /tickets/{ticket}/close` is: the other machine's tab can no longer close a ticket kept here."""
    require_peer(request)
    ticket_moved_to_deck.refuse("close")


@router.post("/agent-messages/tickets/{ticket}/pass")
async def post_relayed_pass(request: Request, ticket: str) -> dict:
    """Refused as `/tickets/{ticket}/pass` is: the other machine's tab can no longer hand a ticket kept here."""
    require_peer(request)
    ticket_moved_to_deck.refuse("pass")


@router.post("/agent-messages/tickets/{ticket}/notify")
async def post_relayed_notify(request: Request, ticket: str) -> dict:
    """Refused: the line that told a tab a ticket was handed to it is gone with the hand-over (`ticket_moved_to_deck`, naming
    `tabs deck add` and `tabs send`)."""
    require_peer(request)
    ticket_moved_to_deck.refuse("notify")


@router.get("/agent-messages/tickets/held")
async def get_relayed_held(request: Request, reader: str, since: str | None = None) -> dict:
    """The tickets kept here that the other machine's tab `reader` holds, each as one line of its list (`tabs ticket mine`
    there; `since` as for `/tickets/held`). Declared before `/agent-messages/tickets/{ticket}`, which would take `held` for an
    id."""
    peer_name, _peer = require_peer(request)
    if not reader.strip():
        raise_error(400, "ticket_bad_relay", "別の機械から届いた票の操作の形が正しくありません", field="reader")
    if since is not None and ticket_view.parse_time(since) is None:
        raise_error(400, "ticket_bad_since", f"since は ISO の時刻で書いてください: {since}")
    return await relay_home.held(peer_name, reader, since)


@router.get("/agent-messages/tickets/{ticket}")
async def get_relayed_ticket(request: Request, ticket: str, reader: str) -> dict:
    """The ticket kept here as the other machine's tab `reader` may read it."""
    peer_name, _peer = require_peer(request)
    return await relay_home.show(peer_name, _known_ticket(ticket), reader)


@router.get("/agent-messages/tickets")
async def get_relayed_tickets(request: Request) -> dict:
    """The tickets kept here outside every boundary, for the other machine's screen (= no title)."""
    peer_name, _peer = require_peer(request)
    return await relay_home.list_tickets(peer_name)
