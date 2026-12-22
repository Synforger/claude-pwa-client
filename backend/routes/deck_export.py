"""The door the other machine reads a whole book of this one through, to move it into a book of its own (`docs/reference/deck.md`, "帳面を移す"): every carried table of the book as JSON
(`backend/deck/merge/book_export.py`). It answers the configured other machine's address only (`require_peer`), reads and keeps nothing, and gives a book kept outside every boundary and no other: a book
inside a boundary never leaves its machine. It is under `/agent-messages`, the path the machines' doors share.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Request

from backend._common import config as _config
from backend._common.errors import raise_error
from backend.deck.doors.open_books import database_of
from backend.deck.merge.book_export import PEER_EXPORT_PATH, export_book
from backend.deck.refused import Refused
from backend.deck.rules.book_declarations import resolve_book
from backend.deck.store.book_declarations import read_declarations
from backend.routes.agent_messages import require_peer

router = APIRouter()


@router.get(PEER_EXPORT_PATH + "/{book}")
async def get_deck_export(request: Request, book: str) -> dict:
    """Every carried table of the book `book` (a book kept here that declares no boundary). → `{ok, machine, book, schema_version, tables}`."""
    require_peer(request)
    try:
        declaration = resolve_book(read_declarations(), book)
    except Refused:
        raise_error(404, "deck_export_unknown_book", "その帳面はこの機械にありません")
    if declaration.boundary is not None:
        raise_error(403, "deck_export_boundary", "境界の中の帳面は、 この機械から出しません")
    exported = await asyncio.to_thread(lambda: export_book(database_of(declaration)))
    return {"ok": True, "machine": _config.MACHINE_NAME, "book": book, **exported}
