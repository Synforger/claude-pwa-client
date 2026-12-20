"""The calling side of `tabs remote-run`: hand a request to the other machine's backend and read how its run goes.

The other machine's doors are `/agent-messages/remote-runs` (`routes/remote_run.py`). What it refuses is given back as it was
refused; a machine that does not answer is `503 remote_run_peer_down`, and a start whose answer never came is `504
remote_run_unconfirmed` (= the run may have begun there). Called by `routes/remote_run.py`.
"""
from __future__ import annotations

from backend._common import config as _config
from backend._common.errors import raise_error
from backend.peers.peer_call import REMOTE_RUNS_PATH, PeerReply, call_peer
from backend.remote_run import run_state

#: How long a start may take: the other machine fetches the commit before it answers
START_TIMEOUT_SEC = 150.0
#: How long reading a run may take
READ_TIMEOUT_SEC = 30.0
#: The words of a request that always cross to the other machine (`cwd` crosses when it is given)
REQUEST_KEYS = ("repo", "ref", "label", "command")

UNKNOWN_MACHINE = "remote_run_unknown_machine"
UNKNOWN_RUN = "remote_run_unknown"
PEER_DOWN = "remote_run_peer_down"
UNCONFIRMED = "remote_run_unconfirmed"
PEER_FAILED = "remote_run_peer_failed"


async def start(machine: str, body: dict) -> dict:
    """Ask `machine` to run the request in `body`. → its answer (`{run_id}`)."""
    peer = _peer(machine)
    request = {key: body.get(key) for key in REQUEST_KEYS}
    if body.get("cwd") is not None:
        request["cwd"] = body["cwd"]
    reply = await call_peer(machine, peer, REMOTE_RUNS_PATH, request, START_TIMEOUT_SEC)
    if reply.status is not None and reply.connected and reply.status < 300:
        return reply.body
    if reply.status is None and reply.connected:
        raise_error(504, UNCONFIRMED, f"{machine} の機械から答えが届きませんでした。 流しは始まっているかもしれません", peer=machine)
    _fail(machine, reply)


async def read(machine: str, run_id: str) -> dict:
    """How the run `run_id` goes on `machine`: `{state, exit_code, tail, log_path}`."""
    peer = _peer(machine)
    if not run_state.RUN_ID_PATTERN.match(run_id):
        raise_error(404, UNKNOWN_RUN, f"その id の流しはありません: {run_id}", id=run_id)
    reply = await call_peer(machine, peer, f"{REMOTE_RUNS_PATH}/{run_id}", None, READ_TIMEOUT_SEC)
    if reply.status == 200:
        return reply.body
    _fail(machine, reply)


def _peer(machine: str) -> dict:
    peer = _config.AGENT_MESSAGE_PEERS.get(machine)
    if peer is None:
        raise_error(400, UNKNOWN_MACHINE, f"その名前の機械は設定にありません: {machine}", machine=machine)
    return peer


def _fail(machine: str, reply: PeerReply) -> None:
    """Give the other machine's refusal back as the HTTP error it was, or say that it did not answer."""
    if reply.status is None:
        raise_error(503, PEER_DOWN, f"{machine} の機械に繋がりませんでした", peer=machine)
    detail = reply.body.get("detail") if isinstance(reply.body.get("detail"), dict) else {}
    raise_error(reply.status if 400 <= reply.status < 600 else 502, detail.get("code") or PEER_FAILED,
                detail.get("message") or f"{machine} の機械が理由を付けずに失敗を返しました (HTTP {reply.status})", peer=machine)
