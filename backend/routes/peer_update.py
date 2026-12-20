"""The doors of `tabs peer-update` (`docs/reference/agent-messages.md`): start the platform's update on the other machine.

`POST /peer-update/{machine}` is called by `tabs peer-update` on this machine and hands the request to the other machine
(`backend/peer_update/relay.py`). `POST /agent-messages/peer-update` is the receiving end: it answers the configured other
machine only, reads no body, and runs the one fixed command of `backend/peer_update/kickstart.py`.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Request

from backend._common.errors import raise_error
from backend._common.local_door import require_this_machine
from backend.peer_update import kickstart, relay
from backend.routes.agent_messages import require_peer

router = APIRouter()

LOCAL_ONLY = "peer_update_local_only"
NO_LABEL = "peer_update_no_label"
FAILED = "peer_update_failed"


@router.post("/peer-update/{machine}")
async def post_peer_update(request: Request, machine: str) -> dict:
    """Ask `machine` to start its update. → `{ok, kicked}` as it answered, or its refusal as it was given."""
    require_this_machine(request, LOCAL_ONLY)
    return await relay.start(machine)


@router.post(relay.PEER_UPDATE_PATH)
async def post_relayed_peer_update(request: Request) -> dict:
    """Start the update service of this machine for the other machine. The request's body is not read. 404
    `peer_update_no_label` when launchd has no such service here; 502 `peer_update_failed` with launchctl's words when the
    start did not go. A service that already runs is left alone and counts as started."""
    require_peer(request)
    kicked = await asyncio.to_thread(kickstart.kick)
    if kicked.no_service:
        raise_error(404, NO_LABEL, f"この機械に更新の service ({kickstart.UPDATE_LABEL}) がありません")
    if not kicked.started:
        raise_error(502, FAILED, f"更新を起こせませんでした: {kicked.message or 'launchctl が答えませんでした'}")
    return {"ok": True, "kicked": True}
