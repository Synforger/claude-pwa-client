"""The doors the other machine's backend carries a Deck notice through (`docs/reference/deck.md`, "知らせをもう 1 台のタブへ運ぶ"): `POST` takes a notice for a tab of this machine and types it
(`backend/deck/doors/notice_relay/notice_take.py`), and `GET` answers its ask-back with the notice this machine kept for that machine (`notice_carry.py`). Both answer the configured other machine's
address only (`require_peer`).
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Body, Request

from backend._common.errors import raise_error
from backend.deck.doors.notice_relay import notice_carry, notice_take
from backend.routes.agent_messages import require_peer

router = APIRouter()


@router.post(notice_carry.PEER_NOTICE_PATH)
async def post_peer_notice(request: Request, body: dict = Body(...)) -> dict:
    """A notice that the other machine kept for one of this machine's tabs (or for a tier, for which this machine picks its tab): typed in as the notice of this machine's own, once."""
    machine, peer = require_peer(request)
    return await notice_take.take(machine, peer, body)


@router.get(notice_carry.PEER_NOTICE_SENT_PATH + "/{book}/{notice_id}")
async def get_peer_notice_sent(request: Request, book: str, notice_id: int) -> dict:
    """What this machine kept as the notice `notice_id` of `book`, for the calling machine to ask back before it types the notice it was carried (the kind, the row, the detail and whom it is owed to)."""
    require_peer(request)
    kept = await asyncio.to_thread(notice_carry.answer_for, book, notice_id)
    if kept is None:
        raise_error(404, "deck_notice_unknown", "その知らせは預かっていません")
    return {"ok": True, **kept}
