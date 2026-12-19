"""Closing a tier, listing the closed tiers and reopening one: `tabs tier-close`, `tabs tier-reopen`, `tabs tier-closed` and the tier
tab's ⋯ menu in the list. The order of the steps is `backend/tier_close/`; this file takes the request in and gives the answer back.

- POST /tiers/close   : close the tier whose tab is named, or with `dry_run` say what closing it would do (the confirmation card)
- POST /tiers/reopen  : reopen a closed tier by its mark
- GET  /tiers/closed  : the closed tiers

A request from a child tab is refused. `evidence` says where the operator's order came from (`operator-door` for the screen,
`operator-said` for a command): the guard's script checks it, this door only passes it on. No answer and no log line carries the
path of a tier except `destination`, which the confirmation card shows the operator.
"""
from __future__ import annotations

from fastapi import APIRouter, Form, Request

from backend._common.local_door import from_this_machine_or_its_screen
from backend._common.errors import raise_error
from backend.tier_close import close_tier, list_closed, reopen_tier

router = APIRouter()


def _require_door(request: Request) -> None:
    """Only this machine and the operator's screen (a device of the tailnet) may use these doors."""
    if not from_this_machine_or_its_screen(request):
        raise_error(403, "tier_close_local_only", "この口は同じ機械の中か、 操作者の画面からだけ使えます")


@router.post("/tiers/close")
async def post_tier_close(
    request: Request,
    tab: str = Form(...),
    evidence: str = Form(...),
    dry_run: bool = Form(False),
    sender: str | None = Form(None),
) -> dict:
    """Close the tier the tab `tab` (an id or a title) is placed for: Deck's rows hidden, the tabs of the tier and below stopped and
    taken out of the list, the folder moved into the parent's `_archive/` (not moved when it is there already or nowhere: `move_skipped`,
    with `folder_state` saying which). `dry_run` only looks. `sender` is the tab that asks
    (its `PWA_SID`), refused when it is a child. → `{"dry_run", "tabs", "hidden", "permanent", "assigned_elsewhere",
    "closed_below", "stops_first", "lines_naming_old_path", "destination", "folder_state", "move_skipped", "mark", "notice"}`; `mark` (null for `dry_run`) reopens it."""
    _require_door(request)
    return await close_tier(tab, evidence=evidence, dry_run=dry_run, caller=sender)


@router.post("/tiers/reopen")
async def post_tier_reopen(
    request: Request,
    mark: str = Form(...),
    evidence: str = Form(...),
    sender: str | None = Form(None),
) -> dict:
    """Reopen the closed tier `mark`: the folder back, the rows shown, the tabs listed again with no claude.
    → `{"mark", "tabs", "rows", "folder_put_back", "still_closed_below"}` (`folder_put_back` is false for a tier closed with no folder
    to move; the last: how many tiers below it, closed earlier, stay closed)."""
    _require_door(request)
    return await reopen_tier(mark, evidence=evidence, caller=sender)


@router.get("/tiers/closed")
async def get_tiers_closed(request: Request) -> dict:
    """The closed tiers, oldest first. → `{"closed": [{"mark", "title", "closed_at", "tabs", "folder_restored"}]}`."""
    _require_door(request)
    return {"closed": list_closed()}
