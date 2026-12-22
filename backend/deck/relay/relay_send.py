"""A call of a door carried to the machine that keeps the book, and what that machine's door answered.

The call is not kept for later: a machine that does not answer is told as `deck_book_unreachable` (503, with `why` and the time the machine was `last_seen`, from the record of
the watch, `peers/peer_health_store.py`) and `sent` says whether the call left (a write may then have been made there: the screen finds out when it reads again). A write
is not left with this machine to be sent when the other wakes: the number `add` answers could not be given, and the commands after it would not join. A machine whose version has
no door for it is told as `deck_peer_version_old` (409). What the other machine's door refuses is answered here as it answered (its status, its code and its words).

The call is written down first (`relay_store.py`), so that the other machine can ask it back before it writes (`relay_take.py`).
Used by `relay_route.py` and `relay_join.py`.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from backend._common import config as _config
from backend._common.errors import raise_error
from backend.deck.book_declaration import RemoteBook
from backend.deck.doors import deck_wake
from backend.deck.doors.peer_books import down_of
from backend.deck.relay import relay_store
from backend.deck.relay.relay_call import READ_METHODS, RelayCall
from backend.deck.relay.relayed_caller import OperatorWords
from backend.peers import peer_health, peer_health_store
from backend.peers.peer_call import call_peer

#: The door of the other machine that takes a carried call, and the one this machine answers the ask-back at (`<path>/<relay id>`).
RELAY_PATH = "/agent-messages/deck/relay"
RELAYED_PATH = "/agent-messages/deck/relayed"
#: How long to wait for the other machine's door (a write is made, and the operator's words asked back, before it answers).
RELAY_TIMEOUT_SEC = 30.0
#: The key a door's answer that is not an object (a list) is wrapped in on the way, since the machines' calls carry objects.
WRAPPED_VALUE = "relayed_value"


@dataclass(frozen=True, slots=True)
class RelayAnswer:
    """What the other machine's door answered: its HTTP status and its body."""

    status: int
    body: Any


def _unreachable(remote: RemoteBook, why: dict | None, *, sent: bool) -> None:
    reason = (why or {}).get("reason", "backend_stopped")
    raise_error(503, "deck_book_unreachable", f"帳面 {remote.name} を持つ {remote.machine} の機械に届きません ({reason})。 書いていません。 しばらくしてからもう一度打ち直してください",
                book=remote.name, machine=remote.machine, why=reason, last_seen=(why or {}).get("last_seen"), sent=sent)


def _version_old(remote: RemoteBook) -> None:
    raise_error(409, "deck_peer_version_old", f"向こうの版が古いので、 {remote.machine} の機械の帳面 {remote.name} は読み書きできません。 向こうの更新が済んでからもう一度打ち直してください",
                machine=remote.machine, book=remote.name)


def _answer_of(remote: RemoteBook, status: int, body: dict) -> RelayAnswer:
    detail = body.get("detail")
    if status == 404 and not (isinstance(detail, dict) and isinstance(detail.get("code"), str)):
        _version_old(remote)
    return RelayAnswer(status, body[WRAPPED_VALUE] if set(body) == {WRAPPED_VALUE} else body)


async def carry(remote: RemoteBook, call: RelayCall, caller: dict[str, Any], words: OperatorWords | None) -> RelayAnswer:
    """Carry `call` to the machine that keeps `remote` and answer what its door answered. Raises the HTTP error the caller reads."""
    peers = _config.AGENT_MESSAGE_PEERS
    if remote.machine not in peers:
        raise_error(404, "deck_unknown_machine", f"その機械はありません: {remote.machine}", machine=remote.machine, book=remote.name)
    peer = peers[remote.machine]
    record = peer_health_store.get(remote.machine)
    if record is not None and record.get("ok") is False:
        _unreachable(remote, down_of(record), sent=False)
    relay_id = uuid.uuid4().hex
    payload = call.payload(relay_id, caller, words.as_json() if words else None)
    writes = call.method not in READ_METHODS
    if writes:
        try:
            relay_store.keep(relay_id, peer=remote.machine, call=payload)
        except OSError:
            raise_error(500, "deck_relay_not_kept", "渡す物を書き留められませんでした。 向こうの機械へは送っていません", machine=remote.machine, book=remote.name)
    reply = await call_peer(remote.machine, peer, RELAY_PATH, payload, timeout=RELAY_TIMEOUT_SEC)
    if reply.status is None:
        why = down_of(await peer_health.record_reply(remote.machine, peer, reply))
        if writes and not reply.connected:
            relay_store.forget(relay_id)
        _unreachable(remote, why, sent=reply.connected)
    answer = _answer_of(remote, reply.status, reply.body)
    if writes and answer.status < 400:
        deck_wake.changed(remote.name)
    return answer
