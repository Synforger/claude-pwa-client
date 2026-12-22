"""The door a tab reads the moves of books into this machine's books through (`docs/reference/deck.md`, "帳面を移す"): for each move that was applied, the map of the numbers its rows had to the numbers
they have now, so that a tab that wrote `<book>#<n>` somewhere finds the row; and the run each setting made, with what it counted (a `dry` run's double candidates are in it). Reads the state only.
It answers calls from this machine only.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Request

from backend._common.local_door import require_this_machine
from backend.deck.merge.merge_state import MergeState

router = APIRouter()


@router.get("/deck/merge-map")
async def get_merge_map(request: Request) -> dict:
    """`{ok, moves: [{machine, book, into, at, map: {old: new}}], runs: {key: run}, pending: {key: why}}`; empty before any move."""
    require_this_machine(request, "deck_merge_map_local_only")
    state = await asyncio.to_thread(MergeState().read)
    moves = [{"machine": move["machine"], "book": move["book"], "into": move["into"], "at": move["at"], "map": move["row_map"]} for move in state["applied"]]
    return {"ok": True, "moves": moves, "runs": state["runs"], "pending": state["pending"]}
