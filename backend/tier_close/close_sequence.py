"""Closes a tier: the one place that holds the order. Called by `routes/tier_close.py`.

  0. see where the folder is (`folder_state`): in its place, in the parent's `_archive/` already, or nowhere; the last two have
     nothing to move, so the guard is not asked at all (not at the look, not at step 4) and the answer says so
  1. look first: Deck's door and the guard's script are both asked with `dry_run`; if either refuses, nothing is done and its
     reason goes back as it is
  2. close the rows of the tier's books (Deck)
  3. stop every tab of the tier and the tiers below it, children and forks too, and take them out of the list; their records
     are written down first, so the tier can be reopened
  4. move the folder (the guard's script; skipped when step 0 found nothing to move); when that fails, the rows come back (2) and the tabs are listed again with no claude
  5. when lines name the old path, tell the tab of the summary tier once

With `dry_run` only step 1 runs, and the answer is what the confirmation card shows. Only one closing or reopening runs at a time
(`operation_lock`), as each changes the tab list and moves a folder.
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass

from backend._common import state
from backend.tier_close import closed_store, deck_door, folder_state, guard_door, refusals, summary_notice, tab_closer
from backend.tier_close.closed_tier import ClosedTier
from backend.tier_close.operation_lock import exclusive
from backend.tier_close.tier_root import TierRoot, tier_root_of
from backend.tier_close.tier_scope import TabPlace, closed_below, tabs_in_scope
from backend.terminal.tab_tier import tab_tier

logger = logging.getLogger(__name__)

#: What the guard would have said for a folder that has nothing to move: nowhere to go, no refusal, no line naming it
NOTHING_TO_MOVE = guard_door.GuardAnswer(None, None, None, 0)


async def close_tier(tab: str, *, evidence: str, dry_run: bool, caller: str | None) -> dict:
    """Close the tier the tab `tab` is the tab of, or look at what closing it would do (`dry_run`). → what the confirmation card
    shows (`tabs`, `hidden`, `permanent`, `assigned_elsewhere`, `closed_below`, `stops_first`, `lines_naming_old_path`, `destination`,
    `folder_state`, `move_skipped`) and, for a real run, the `mark` the closed tier is reopened by and `notice` (how the summary tier was told)."""
    refusals.require_evidence(evidence)
    refusals.refuse_a_child(caller)
    root = tier_root_of(tab)
    async with exclusive():
        tab_ids = tabs_in_scope(_places(), root.agent_id, root.tier)
        if caller in tab_ids:
            refusals.caller_inside()
        place = folder_state.folder_state(root.absolute)
        preview = await _look_first(root, evidence, dry_run, place)
        card = {"dry_run": dry_run, "tabs": len(tab_ids), "hidden": preview.deck.hidden, "permanent": preview.deck.permanent,
                "assigned_elsewhere": preview.deck.assigned_elsewhere,
                "stops_first": preview.guard.stops_first,
                "lines_naming_old_path": preview.guard.lines_naming_old_path, "destination": preview.guard.destination,
                "closed_below": closed_below([tier.tier_id for tier in closed_store.load()], root.tier_id),
                "folder_state": place, "move_skipped": folder_state.is_move_skipped(place),
                "mark": None, "notice": summary_notice.NONE_NEEDED}
        if dry_run:
            return card
        mark, moved = await _close(root, evidence, tab_ids, place)
        notice = await summary_notice.tell_summary_tier(preview.receiver, moved.lines_naming_old_path)
        return {**card, "dry_run": False, "mark": mark.mark, "destination": moved.destination,
                "lines_naming_old_path": moved.lines_naming_old_path, "notice": notice}


@dataclass(frozen=True)
class _Preview:
    """What step 1 learned: Deck's and the guard's answers, and the tab to tell afterwards."""

    deck: deck_door.DeckAnswer
    guard: guard_door.GuardAnswer  # NOTHING_TO_MOVE when the folder has nothing to move
    receiver: str | None


async def _look_first(root: TierRoot, evidence: str, dry_run: bool, place: str) -> _Preview:
    skipped = folder_state.is_move_skipped(place)
    doors = [("deck", deck_door.is_available())] + ([] if skipped else [("guard", guard_door.is_available())])
    missing = [name for name, there in doors if not there]
    if missing:
        refusals.unavailable(missing)
    try:
        deck = await deck_door.close_books(root.tier_id, dry_run=True)
    except deck_door.DeckRefused as error:
        refusals.refused("deck", str(error))
    guard = NOTHING_TO_MOVE if skipped else await guard_door.archive(root.folder, evidence, dry_run=True)
    if guard.refused:
        refusals.refused("guard", guard.refused)
    return _Preview(deck, guard, None if dry_run else await asyncio.to_thread(summary_notice.receiver_for, root.absolute))


async def _close(root: TierRoot, evidence: str, tab_ids: list[str], place: str) -> tuple[ClosedTier, guard_door.GuardAnswer]:
    """Steps 2 to 4 → the closed tier and the guard's answer for the move (`NOTHING_TO_MOVE` when the folder had none). The closed tier is written down before the first tab goes, so that a stop in the middle leaves a record of the tabs."""
    skipped = folder_state.is_move_skipped(place)
    mark = ClosedTier(mark=uuid.uuid4().hex[:12], tier_id=root.tier_id, title=root.title, closed_at=time.time(),
                      move_skipped=place if skipped else None, tabs=tab_closer.records_of(tab_ids))
    try:
        await deck_door.close_books(root.tier_id, dry_run=False)
    except deck_door.DeckRefused as error:
        refusals.refused("deck", str(error))
    closed_store.save(mark)
    await tab_closer.close_tabs(tab_ids)
    if skipped:
        logger.info("tier closed mark=%s tabs=%d folder=%s, no move", mark.mark, len(tab_ids), place)
        return mark, NOTHING_TO_MOVE
    moved = await guard_door.archive(root.folder, evidence, dry_run=False)
    if moved.refused or moved.destination is None:
        await _undo(mark)
        refusals.refused("guard", moved.refused or "the guard's script did not say where the folder went")
    mark.destination = moved.destination
    closed_store.save(mark)
    logger.info("tier closed mark=%s tabs=%d lines=%d", mark.mark, len(tab_ids), moved.lines_naming_old_path)
    return mark, moved


async def _undo(mark: ClosedTier) -> None:
    """The folder did not move: the rows come back and the tabs are listed again (their claude stays stopped)."""
    try:
        await deck_door.reopen_books(mark.tier_id)
    except deck_door.DeckRefused:
        logger.error("tier close: the rows of a tier that did not close could not be shown again mark=%s", mark.mark)
    tab_closer.restore_tabs(mark.tabs)
    closed_store.remove(mark.mark)


def _places() -> list[TabPlace]:
    return [TabPlace(meta.id, meta.agent_id, tab_tier(meta.id), meta.parent_id) for meta in state.sessions_meta.values()]
