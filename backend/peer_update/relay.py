"""The calling side of `tabs peer-update`: ask the other machine's backend to start its update.

The other machine's door is `PEER_UPDATE_PATH` (`routes/peer_update.py`). What it refuses is given back as it was refused; a
machine that does not connect is `503 peer_update_peer_down`, and one that was reached but gave no answer in time is `504
peer_update_unconfirmed` (= it may have started). Called by `routes/peer_update.py`.
"""
from __future__ import annotations

import asyncio

from backend._common import config as _config
from backend._common.errors import raise_error
from backend.peers.peer_call import call_peer

#: The door of the receiving end, under `/agent-messages` because the company machine's public door passes only that.
PEER_UPDATE_PATH = "/agent-messages/peer-update"
#: How long the call to the other machine waits to connect and for each read of the answer. `tabs peer-update` has to end within
#: 10 seconds when the machine does not answer, so the longest the whole call may take (`WHOLE_CALL_LIMIT_SEC`) and the wait of
#: `backend/cli/peer_update.py` for this backend are both set under it, in that order.
CALL_TIMEOUT_SEC = 6.0
#: The limit on the whole call, a little over one wait, so that a machine that does not connect is told by the call itself (503)
#: and this limit only cuts a connection that opened and then gave no answer.
WHOLE_CALL_LIMIT_SEC = CALL_TIMEOUT_SEC + 1.0

UNKNOWN_MACHINE = "peer_update_unknown_machine"
PEER_DOWN = "peer_update_peer_down"
UNCONFIRMED = "peer_update_unconfirmed"
PEER_FAILED = "peer_update_peer_failed"


async def start(machine: str) -> dict:
    """Ask `machine` to start its update. → its answer (`{ok, kicked}`). The request carries no body: the other machine
    accepts nothing from it."""
    peer = _config.AGENT_MESSAGE_PEERS.get(machine)
    if peer is None:
        raise_error(400, UNKNOWN_MACHINE, f"その名前の機械は設定にありません: {machine}", machine=machine)
    try:
        reply = await asyncio.wait_for(call_peer(machine, peer, PEER_UPDATE_PATH, {}, CALL_TIMEOUT_SEC), WHOLE_CALL_LIMIT_SEC)
    except TimeoutError:
        raise_error(504, UNCONFIRMED, f"{machine} の機械から {WHOLE_CALL_LIMIT_SEC:g} 秒の間に答えが届きませんでした。 更新は起きているかもしれません", peer=machine)
    if reply.status is not None and reply.status < 300:
        return reply.body
    if reply.status is None and reply.connected:
        raise_error(504, UNCONFIRMED, f"{machine} の機械から答えが届きませんでした。 更新は起きているかもしれません", peer=machine)
    if reply.status is None:
        raise_error(503, PEER_DOWN, f"{machine} の機械に繋がりませんでした", peer=machine)
    detail = reply.body.get("detail") if isinstance(reply.body.get("detail"), dict) else {}
    raise_error(reply.status if 400 <= reply.status < 600 else 502, detail.get("code") or PEER_FAILED,
                detail.get("message") or f"{machine} の機械が理由を付けずに失敗を返しました (HTTP {reply.status})", peer=machine)
