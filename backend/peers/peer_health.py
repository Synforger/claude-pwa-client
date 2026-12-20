"""Writes down whether another machine answered: after a look of the watch and after a message was handed over. A
machine that does not answer is also looked up on the tailnet, to tell a machine that is off (asleep, no power, no
network) from a backend that is not running. When one has not answered for `DOWN_NOTICE_SEC`, and when it answers again
after that, the operator's phone gets one push each (`peer_health_judgement.notice_of` decides, and the mark in the
record keeps it to one even over a restart of the backend). `CPC_PEER_DOWN_NOTICE_SEC` shortens the wait for tests of
the whole path.

Used by `peer_patrol.py`, `peer_send.py` and `outbox_flush.py`.
"""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone

from backend.peers import peer_health_store, tailnet_peers
from backend.peers.peer_call import PeerReply
from backend.peers.peer_health_judgement import (
    DOWN_NOTICE_SEC, NOTICE_DOWN, next_record, notice_of, notice_words, with_down_notice_mark,
)
from backend.push import push

logger = logging.getLogger(__name__)

# What `last_error` says when the other backend did not answer at all (= the request could not be sent / was sent and no
# answer came); an answer that is not 200 is `http_<status>`.
UNREACHABLE = "unreachable"
NO_ANSWER = "no_answer"
_OK = 200


def _down_notice_sec() -> float:
    try:
        return float(os.environ.get("CPC_PEER_DOWN_NOTICE_SEC", DOWN_NOTICE_SEC))
    except ValueError:
        return DOWN_NOTICE_SEC


def _error_of(reply: PeerReply) -> str | None:
    if reply.status == _OK:
        return None
    if reply.status is not None:
        return f"http_{reply.status}"
    return NO_ANSWER if reply.connected else UNREACHABLE


async def record_reply(name: str, peer: dict, reply: PeerReply) -> dict:
    """Write down what `reply` (a call to the machine `name`) says: it answers when the status is 200. When it does not,
    the tailnet is asked about it too. The notice this look calls for is decided together with the record, under the
    store's lock (= a look and a send at the same time send one), and pushed after the record is written. → the record."""
    error = _error_of(reply)
    ok = error is None
    tailnet = {"online": None, "last_seen": None}
    if not ok:
        tailnet = await asyncio.to_thread(tailnet_peers.peer_status, peer["address"])
    now = datetime.now(timezone.utc)
    notices: list[tuple[str, dict | None]] = []

    def change(previous: dict | None) -> dict:
        record = next_record(previous, ok=ok, error=error, tailnet=tailnet, now=now)
        kind = notice_of(previous, record, now, down_after_sec=_down_notice_sec())
        if kind is None:
            return record
        notices.append((kind, previous))
        return with_down_notice_mark(record) if kind == NOTICE_DOWN else record

    record = peer_health_store.update(name, change)
    for kind, previous in notices:
        await _push_notice(kind, name, previous, record, now)
    return record


async def _push_notice(kind: str, name: str, previous: dict | None, record: dict, now: datetime) -> None:
    """Push one notice to every subscription. A push that fails is logged and does not stop the record or the watch."""
    title, body = notice_words(kind, name, previous, record, now)
    try:
        await push.broadcast_push(body, title=title, session_id=None)
    except Exception as exc:
        logger.warning("peer %s: the %s notice could not be pushed: %s", name, kind, exc)
    else:
        logger.info("peer %s: pushed the %s notice: %s / %s", name, kind, title, body)
