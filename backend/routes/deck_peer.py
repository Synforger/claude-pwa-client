"""The doors the other machine's backend reads this machine's Deck through, for its screen (`docs/reference/deck.md`, "もう 1 台の帳面"):
"your turn" and the list, each from the books that have no boundary only (`backend/deck/doors/peer_given.py`). They answer the
configured other machine's address only (`require_peer`), read and never write, and keep nothing. The other machine's screen puts
the rows next to its own (`backend/deck/doors/peer_books.py`). They are under `/agent-messages`, the path the machines' doors share.

Two doors are about the operator's decision of a proposal on the other machine's screen (`docs/reference/deck.md`, "もう 1 台の提案を決める"): `POST decide` takes the decision
that machine carried and writes it in a book given here (`peer_take.py`), and `GET decided/<id>` answers its ask-back with what this machine wrote down when it carried a decision there
(`peers/decided_store.py`). Both answer the configured other machine's address only.

One door is about a done of a book the other machine keeps, whose row a tab of this machine took up (`docs/reference/deck.md`, "着手で見積もり、 済で実績"): `POST actuals`
counts that tab's stretches from this machine's records (`doors/actual_fill.py`) and answers numbers and reason codes only (`doors/actual_peer.py`).

Two doors are about a book of this machine that the other machine declares as kept here (`peer:<this machine>`, `docs/reference/deck.md`, "もう 1 台に在る帳面"): `POST relay` takes a call of a
door of the tabs or of the screen that the other machine carried, and runs this machine's own door for it with the carried caller (`deck/relay/relay_take.py`), and `GET relayed/<id>` answers
its ask-back with what this machine wrote down when it carried a call there (`deck/relay/relay_store.py`). Both answer the configured other machine's address only.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Body, Request
from fastapi.responses import JSONResponse

from backend._common import config as _config
from backend._common.errors import raise_error
from backend.deck.doors import actual_fill, change_notice, peer_given, peer_take
from backend.deck.doors.actual_peer import ACTUALS_PATH, request_of
from backend.deck.doors.agent_names import agent_names, machine_display_name
from backend.deck.doors.peer_books import PEER_ITEMS_PATH, PEER_YOUR_TURN_PATH
from backend.deck.doors.peer_carry import PEER_DECIDE_PATH, PEER_DECIDED_PATH
from backend.deck.relay import relay_take
from backend.deck.relay.relay_send import RELAY_PATH, RELAYED_PATH
from backend.routes.agent_messages import require_peer

router = APIRouter()


@router.get(PEER_YOUR_TURN_PATH)
async def get_peer_your_turn(request: Request) -> dict:
    """The rows that wait for the operator and the answered ones, of the books kept outside every boundary."""
    require_peer(request)
    return {"ok": True, "machine": _config.MACHINE_NAME, "machine_display_name": machine_display_name(), "agents": agent_names(), **await asyncio.to_thread(peer_given.your_turn)}


@router.get(PEER_ITEMS_PATH)
async def get_peer_items(request: Request) -> dict:
    """Every row of the books kept outside every boundary, as `GET /deck/operator/items` gives them."""
    require_peer(request)
    return {"ok": True, "machine": _config.MACHINE_NAME, "machine_display_name": machine_display_name(), "agents": agent_names(), **await asyncio.to_thread(peer_given.items)}


@router.post(change_notice.PEER_PATH)
async def post_peer_change_notice(request: Request, body: dict = Body(...)) -> dict:
    """The other machine tells a change of Deck (`id`, `title`, `what`, `do`): it is kept, and told to the tabs of this machine whose claude is running; the others read it
    when they start (`tabs deck mine`). The same note is not told twice (its `id`)."""
    require_peer(request)
    try:
        told = await change_notice.receive(body)
    except ValueError as error:
        raise_error(400, "deck_change_notice_invalid", str(error))
    return {"ok": True, "machine": _config.MACHINE_NAME, "told": told}


@router.post(PEER_DECIDE_PATH)
async def post_peer_decide(request: Request, body: dict = Body(...)) -> dict:
    """The operator's decision of a proposal (or a row of no proposal) of a book given here, carried from the other machine's screen: written here as the operator who used that screen."""
    machine, peer = require_peer(request)
    return {**await peer_take.take(machine, peer, body), "machine": _config.MACHINE_NAME}


@router.get(PEER_DECIDED_PATH + "/{decision_id}")
async def get_peer_decided(request: Request, decision_id: str) -> dict:
    """What this machine wrote down when it carried the decision `decision_id` to the calling machine, for that machine to ask back before it writes anything."""
    machine, _ = require_peer(request)
    row = peer_take.answer_for(machine, decision_id)
    if row is None:
        raise_error(404, "deck_peer_decision_unknown", "その決めは運んでいません")
    return row


@router.post(RELAY_PATH)
async def post_peer_relay(request: Request, body: dict = Body(...)) -> JSONResponse:
    """A call of a door of Deck (the tabs' or the screen's) for a book of this machine, carried from the other machine: run by this machine's own door with the carried caller, answered as that door answered."""
    machine, peer = require_peer(request)
    return await relay_take.take(request.app, machine, peer, body)


@router.get(RELAYED_PATH + "/{relay_id}")
async def get_peer_relayed(request: Request, relay_id: str) -> dict:
    """What this machine wrote down when it carried the call `relay_id` to the calling machine, for that machine to ask back before it writes anything."""
    machine, _ = require_peer(request)
    row = relay_take.answer_for(machine, relay_id)
    if row is None:
        raise_error(404, "deck_relay_unknown", "その呼びは運んでいません")
    return row


@router.post(ACTUALS_PATH)
async def post_peer_actuals(request: Request, body: dict = Body(...)) -> dict:
    """What the records of this machine give for stretches of its tabs, for a done the other machine is making."""
    require_peer(request)
    spans, holder = request_of(body)
    counted = await asyncio.to_thread(actual_fill.count_here, spans, holder)
    return {"ok": True, **counted.as_json()}
