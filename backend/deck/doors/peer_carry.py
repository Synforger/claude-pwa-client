"""The operator's decision of a proposal of the other machine, carried there from the screen of this one.

The screen shows the other machine's proposals next to this machine's own (`peer_books.py`) and puts "Pass" and "Take back" on them as on its own. A proposal and its
tab are that machine's, so the decision is written in that machine's book, by that machine's backend (`routes/deck_peer.py`, `peer_take.py`); this machine only
carries it. The way it crosses is the one the operator's words cross by (`peers/said_store.py`, `routes/agent_messages.py`): this machine writes the decision down
(`peers/decided_store.py`) before it goes out, and that machine asks it back before it writes anything.

The decision is not kept for later: a machine that does not answer is told to the screen (`deck_peer_no_answer`, 504; `sent` says whether the call left, and so whether the decision
may have been written there, which the screen finds when it reads the proposals again), and nothing is written then; a machine whose version has no door for it is told as
`deck_peer_version_old` (409). What that machine refuses (the rows a decision does not pass, a proposal that is gone, a book it does not give) is answered here as it answered:
the same status and the same refusal, so the screen reads it as it reads the refusal of its own machine.

Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import uuid
from typing import Any

from backend._common import config as _config
from backend._common.errors import raise_error
from backend.deck.doors.peer_books import down_of
from backend.peers import decided_store, peer_health, peer_health_store
from backend.peers.decided_store import KINDS
from backend.peers.peer_call import call_peer

#: The door of the other machine that takes a decision, and the one this machine answers the ask-back at (`<path>/<decision id>`).
PEER_DECIDE_PATH = "/agent-messages/deck/decide"
PEER_DECIDED_PATH = "/agent-messages/deck/decided"
#: How long to wait for the other machine to write a decision (it writes a proposal's rows in one transaction, and asks this machine back first).
PEER_DECIDE_TIMEOUT_SEC = 30.0


def _no_answer(machine: str, why: dict | None, *, sent: bool) -> None:
    raise_error(504, "deck_peer_no_answer", f"向こうの機械 ({machine}) が答えません。 決めは書いていません", machine=machine, sent=sent, **({"why": why} if why else {}))


def _relay_refusal(machine: str, status: int, body: dict) -> None:
    """The other machine's refusal, answered as it gave it (its code, its sentence and the rows it names), so the screen reads it as it reads its own."""
    detail = body.get("detail")
    if not isinstance(detail, dict) or not isinstance(detail.get("code"), str):
        if status == 404:
            raise_error(409, "deck_peer_version_old", f"向こうの版が古いので、 {machine} の機械は決めを受けられません。 向こうの更新が済んでからもう一度押してください", machine=machine)
        raise_error(502, "deck_peer_bad_answer", f"向こうの機械 ({machine}) の答えが読めません (HTTP {status})", machine=machine)
    params = detail.get("params") if isinstance(detail.get("params"), dict) else {}
    raise_error(status, detail["code"], str(detail.get("message") or detail["code"]), **{**params, "machine": machine})


async def carry(machine: str, kind: str, *, book: str, proposal: int | None = None, entry: int | None = None, item: int | None = None, note: str | None = None) -> dict[str, Any]:
    """Carry the decision `kind` (`decided_store.KINDS`) to `machine` and answer what it answered. Raises the HTTP error the screen reads."""
    peers = _config.AGENT_MESSAGE_PEERS
    if machine not in peers or kind not in KINDS:
        raise_error(404, "deck_unknown_machine", f"その機械はありません: {machine}", machine=machine)
    peer = peers[machine]
    record = peer_health_store.get(machine)
    if record is not None and record.get("ok") is False:
        _no_answer(machine, down_of(record), sent=False)
    words = (note or "").strip()
    decision_id = uuid.uuid4().hex
    try:
        decided_store.keep(decision_id, peer=machine, kind=kind, book=book, proposal=proposal, entry=entry, item=item, note=words)
    except OSError:
        raise_error(500, "deck_peer_not_kept", "決めを書き留められませんでした。 向こうの機械へは送っていません", machine=machine)
    payload = {"decision_id": decision_id, "kind": kind, "book": book, "proposal": proposal, "entry": entry, "item": item, "note": words, "from_machine": _config.MACHINE_NAME}
    reply = await call_peer(machine, peer, PEER_DECIDE_PATH, payload, timeout=PEER_DECIDE_TIMEOUT_SEC)
    if reply.status is None:
        why = down_of(await peer_health.record_reply(machine, peer, reply))
        if not reply.connected:
            decided_store.forget(decision_id)
        _no_answer(machine, why, sent=reply.connected)
    if reply.status != 200 or reply.body.get("ok") is not True:
        _relay_refusal(machine, reply.status, reply.body)
    return {key: value for key, value in reply.body.items() if key != "machine"} | {"machine": machine}
