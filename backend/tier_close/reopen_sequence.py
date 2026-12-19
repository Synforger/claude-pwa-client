"""Reopens a closed tier, in the order the closing reversed: the guard moves the folder back, Deck shows the rows again, and the
tabs are listed again with no claude (a tab starts when the next message reaches it). Called by `routes/tier_close.py`.

A tier closed with no folder to move (`move_skipped`) has no folder to put back: only the rows and the tabs come back.

Each step that was done is written down before the next one, so a reopening that stopped can be run again and goes on from
there. The closed tier is forgotten only when all three are done. A refusal of the guard changes nothing.
"""
from __future__ import annotations

import logging

from backend._common.errors import raise_error
from backend.tier_close import closed_store, deck_door, guard_door, refusals, tab_closer
from backend.tier_close.closed_tier import ClosedTier
from backend.tier_close.operation_lock import exclusive
from backend.tier_close.tier_scope import closed_below

logger = logging.getLogger(__name__)


def list_closed() -> list[dict]:
    """The closed tiers, oldest first, as the screen and `tabs tier-closed` show them: the mark, the title of the tier's tab, when it
    was closed and how many tabs it took. No path is in it."""
    return [{"mark": tier.mark, "title": tier.title, "closed_at": tier.closed_at, "tabs": len(tier.tabs),
             "folder_restored": tier.folder_restored} for tier in closed_store.load()]


async def reopen_tier(mark: str, *, evidence: str, caller: str | None) -> dict:
    """Bring the closed tier `mark` back. → `{"mark", "tabs", "rows", "folder_put_back", "still_closed_below"}`: how many tabs were listed again, how many
    rows came back, whether the folder was put back (`folder_put_back`: false for a tier closed with no folder to move, as no folder was moved), and how many tiers below it, closed earlier, stay closed (each is reopened by its own mark)."""
    refusals.require_evidence(evidence)
    refusals.refuse_a_child(caller)
    tier = closed_store.find(mark)
    if tier is None:
        raise_error(404, "tier_close_unknown_mark", "その印の閉じた段はありません (`tabs tier-closed` で見られます)", mark=mark)
    async with exclusive():
        await _put_folder_back(tier, evidence)
        rows = await _show_rows(tier)
        tabs = tab_closer.restore_tabs(tier.tabs)
        closed_store.remove(tier.mark)
    below = closed_below([known.tier_id for known in closed_store.load()], tier.tier_id)
    logger.info("tier reopened mark=%s tabs=%d rows=%d still_closed_below=%d", mark, tabs, rows, below)
    return {"mark": mark, "tabs": tabs, "rows": rows, "folder_put_back": tier.destination is not None and not tier.move_skipped, "still_closed_below": below}


async def _put_folder_back(tier: ClosedTier, evidence: str) -> None:
    if tier.move_skipped or tier.folder_restored or tier.destination is None:
        return
    if not guard_door.is_available():
        refusals.unavailable(["guard"])
    answer = await guard_door.restore(tier.destination, evidence)
    if answer.refused:
        refusals.refused("guard", answer.refused)
    tier.folder_restored = True
    closed_store.save(tier)


async def _show_rows(tier: ClosedTier) -> int:
    if not deck_door.is_available():
        refusals.unavailable(["deck"])
    try:
        return await deck_door.reopen_books(tier.tier_id)
    except deck_door.DeckRefused as error:
        refusals.refused("deck", str(error))
