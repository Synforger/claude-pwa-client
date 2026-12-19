"""The doors the other machine's backend reads this machine's Deck through, for its screen (`docs/reference/deck.md`, "もう 1 台の帳面"):
"your turn" and the list, each from the books that have no boundary only (`backend/deck/doors/peer_given.py`). They answer the
configured other machine's address only (`require_peer`), read and never write, and keep nothing. The other machine's screen puts
the rows next to its own (`backend/deck/doors/peer_books.py`). They are under `/agent-messages`, the path the machines' doors share.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Request

from backend._common import config as _config
from backend.deck.doors import peer_given
from backend.deck.doors.peer_books import PEER_ITEMS_PATH, PEER_YOUR_TURN_PATH
from backend.routes.agent_messages import require_peer

router = APIRouter()


@router.get(PEER_YOUR_TURN_PATH)
async def get_peer_your_turn(request: Request) -> dict:
    """The rows that wait for the operator and the answered ones, of the books kept outside every boundary."""
    require_peer(request)
    return {"ok": True, "machine": _config.MACHINE_NAME, **await asyncio.to_thread(peer_given.your_turn)}


@router.get(PEER_ITEMS_PATH)
async def get_peer_items(request: Request) -> dict:
    """Every row of the books kept outside every boundary, as `GET /deck/operator/items` gives them."""
    require_peer(request)
    return {"ok": True, "machine": _config.MACHINE_NAME, **await asyncio.to_thread(peer_given.items)}
