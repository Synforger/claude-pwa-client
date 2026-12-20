"""Hands a message to another machine's backend, or keeps it when that machine does not answer.

A message gets an id when it is first handed over, and keeps it when it is sent again from the outbox, so that the other
machine delivers it once even when the first send did arrive and only the answer was lost (`seen_message_ids.py`). A
message is kept (answer `outbox: true`) when the machine could not be reached or gave no answer, when the proxy in front
of its backend (Tailscale serve) answered that the backend is not there, and when messages kept earlier for the same
machine are still waiting (they go first, `outbox_flush.py`). A machine that answers and refuses
gives its refusal back to the sender; nothing is kept for that.

Used by `routes/agent_messages.py` after it has checked the message.
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone

from backend._common.errors import raise_error
from backend.peers import outbox_flush, outbox_store, peer_health, peer_health_store, said_store
from backend.peers.outbox_judgement import words_taken
from backend.peers.peer_call import RELAYED_PATH, PeerReply, call_peer
from backend.peers.peer_health_judgement import EARLIER_WAITING, error_code, reason_of, unreachable_message

logger = logging.getLogger(__name__)

# What the proxy in front of the other backend (Tailscale serve) answers when the backend behind it does not take the
# connection (502, 503: the message did not reach it) or took it and did not answer in time (504: it may have). The
# backend's own errors carry a code (`detail.code`); the proxy's do not.
_PROXY_NOT_REACHED = (502, 503)
_PROXY_TIMED_OUT = 504

# The flushes started for a message queued behind earlier ones (= kept here so that they are not collected while running).
_flushes: set[asyncio.Task] = set()


def _earlier_waiting_message(name: str) -> str:
    return f"{name} の機械宛ての、 先に預かった連絡がまだ届いていません。 順に届けます"


def _outbox_answer(peer_name: str, tab: str, reason: str, message: str, record: dict | None, *,
                   carries_words: bool = False) -> dict:
    """`operator_said` is False because nothing has arrived yet; `operator_said_kept` says the operator's words are kept with
    the message and go with it."""
    answer = {"ok": True, "outbox": True, "to": f"{peer_name}:{tab}", "reason": reason, "message": message,
              "peer_state": record, "operator_said": False}
    return {**answer, "operator_said_kept": True} if carries_words else answer


def _keep(entry: dict, record: dict | None, reason: str, message: str, *, maybe_delivered: bool = False) -> dict:
    """Write the message into the outbox and answer that it is kept. 502 with the code of the reason when it cannot be
    written (= it is not kept, and the sender is told it did not arrive)."""
    try:
        outbox_store.keep({**entry, "kept_at": time.time(), "tries": 0, "maybe_delivered": maybe_delivered})
    except OSError as error:
        logger.error("message to %s:%s could not be kept: %s", entry["peer"], entry["to"], error)
        raise_error(502, error_code(record), message, peer=entry["peer"])
    logger.info("message %s to %s:%s kept (%s)", entry["id"], entry["peer"], entry["to"], reason)
    return _outbox_answer(entry["peer"], entry["to"], reason, message, record,
                          carries_words="operator_said_text" in entry)


async def send(peer_name: str, peer: dict, *, tab: str, sender: str, title: str, text: str,
               operator_said_text: str | None = None) -> dict:
    """Hand a message from the tab `sender` (named `title`) to the tab `tab` of the machine `peer_name`. `operator_said_text`
    is the operator's words the sending backend has already judged (None: none go with it); they are written down for the
    other machine to ask back (`said_store.py`) before the message goes out or is kept. → the other machine's answer with
    `to` added and `operator_said` as that machine says it (a bool; False, with the reason `other_machine`, when it does not
    say and words were sent), or the outbox answer (`outbox: true`, why, the machine's record; the words are kept with the
    message). The other machine's refusal is raised as the same HTTP error."""
    entry = {"id": uuid.uuid4().hex, "peer": peer_name, "to": tab, "from_session": sender, "from_title": title,
             "text": text, **({"operator_said_text": operator_said_text} if operator_said_text is not None else {})}
    if operator_said_text is not None:
        _write_down_words(entry)
    if outbox_store.pending(peer_name):
        record = peer_health_store.get(peer_name)
        if record is not None and record.get("ok"):
            task = asyncio.create_task(outbox_flush.flush_peer(peer_name))
            _flushes.add(task)
            task.add_done_callback(_flushes.discard)
            return _keep(entry, record, EARLIER_WAITING, _earlier_waiting_message(peer_name))
        return _keep(entry, record, reason_of(record), unreachable_message(peer_name, record, datetime.now(timezone.utc)))
    reply = await call_peer(peer_name, peer, RELAYED_PATH, outbox_flush.relay_payload(entry))
    if reply.status is None or _from_the_proxy(reply):
        record = await peer_health.record_reply(peer_name, peer, reply)
        return _keep(entry, record, reason_of(record), unreachable_message(peer_name, record, datetime.now(timezone.utc)),
                     maybe_delivered=reply.connected if reply.status is None else reply.status == _PROXY_TIMED_OUT)
    if reply.status != 200:
        _raise_refusal(peer_name, reply)
    await peer_health.record_reply(peer_name, peer, reply)
    return {**reply.body, "to": f"{peer_name}:{reply.body.get('to', tab)}", **words_taken(reply.body, operator_said_text is not None)}


def _write_down_words(entry: dict) -> None:
    """Write down the words the message carries, so that the other machine can ask back before it puts them in a tab. 502
    when they cannot be written: nothing has been sent yet, and words that cannot be confirmed would be dropped there."""
    try:
        said_store.keep(entry["id"], peer=entry["peer"], to=entry["to"], from_session=entry["from_session"],
                        text=entry["text"], said=entry["operator_said_text"])
    except OSError as error:
        logger.error("the operator's words for message %s could not be written down: %s", entry["id"], error)
        raise_error(502, "agent_message_said_not_kept", "操作者の発話を書き留められなかったため、 何も送っていません",
                    peer=entry["peer"])


def _from_the_proxy(reply: PeerReply) -> bool:
    """Whether the answer came from the proxy in front of the other backend, not from the backend: a gateway status with
    no code of the backend's own."""
    detail = reply.body.get("detail")
    has_code = isinstance(detail, dict) and bool(detail.get("code"))
    return reply.status in (*_PROXY_NOT_REACHED, _PROXY_TIMED_OUT) and not has_code


def _raise_refusal(peer_name: str, reply: PeerReply) -> None:
    """Give the other machine's refusal back to the sender as the HTTP error it was."""
    detail = reply.body.get("detail") if isinstance(reply.body.get("detail"), dict) else {}
    params = {k: v for k, v in (detail.get("params") or {}).items() if k not in ("status_code", "code", "message")}
    raise_error(reply.status if 400 <= reply.status < 600 else 502, detail.get("code") or "agent_message_peer_failed",
                detail.get("message") or f"{peer_name} の機械が理由を付けずに失敗を返しました (HTTP {reply.status})。 "
                "届いたかもしれないので、 もう一度送る前に相手のタブで確かめてください",
                **{**params, "peer": peer_name})
