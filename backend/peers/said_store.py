"""The operator's words this machine carried to another machine, written down so that machine can ask back.

A message for a tab of another machine may carry the words the operator typed in the sending tab (`operator_said_text`).
The receiving machine cannot tell from the connection alone that this machine wrote them: a tab of that machine, or a tab
here that sets the address of the call, could post the same body. So before the receiving machine puts the words in a
tab's conversation it asks `GET /agent-messages/peer-said/<message id>`, and this machine answers from what it wrote down
here, before the message went out or was kept: the message's id, its receiver (`to`), its sender (`from_session`), the sha256
of its text and the words. One file each, `<message id>.json` in `PEER_SAID_DIR`, and the machine it was written for
(`peer`, never answered). A row is dropped `RETENTION_SEC` after it was written, an hour after a kept message is dropped
(`outbox_judgement.EXPIRY_SEC`).

Used by `peer_send.py` (writes) and `routes/agent_messages.py` (the door that answers).
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time

from backend._common.paths import PEER_SAID_DIR
from backend._common.state import atomic_write_text
from backend.peers.outbox_judgement import EXPIRY_SEC

logger = logging.getLogger(__name__)

# A kept message is dropped after `EXPIRY_SEC`; the words are answered for an hour longer.
RETENTION_SEC = EXPIRY_SEC + 3600
# What a message id looks like (= `peer_send.send` makes it with uuid4().hex), so that an id from a call names no other file.
_ID = re.compile(r"[0-9a-f]{32}")
# The fields the door answers with.
ANSWER_FIELDS = ("message_id", "to", "from_session", "text_sha256", "operator_said_text")


def text_sha256(text: str) -> str:
    """The lower-case hex sha256 of the UTF-8 text (= what the receiving machine computes from the body it got)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def keep(message_id: str, *, peer: str, to: str, from_session: str, text: str, said: str, now: float | None = None) -> None:
    """Write down the words carried for the message `message_id`, and drop the rows that are past `RETENTION_SEC`. Raises
    OSError when they cannot be written (= the message must not go out with words that cannot be confirmed)."""
    now = time.time() if now is None else now
    _drop_old(now)
    row = {"message_id": message_id, "peer": peer, "to": to, "from_session": from_session,
           "text_sha256": text_sha256(text), "operator_said_text": said, "at": now}
    PEER_SAID_DIR.mkdir(parents=True, exist_ok=True)
    atomic_write_text(PEER_SAID_DIR / f"{message_id}.json", json.dumps(row, ensure_ascii=False, indent=2))


def read(message_id: str, now: float | None = None) -> dict | None:
    """The row written for `message_id`, or None when there is none, it is past `RETENTION_SEC`, or it cannot be read."""
    if not _ID.fullmatch(message_id):
        return None
    now = time.time() if now is None else now
    try:
        row = json.loads((PEER_SAID_DIR / f"{message_id}.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        logger.warning("the words carried for message %s could not be read", message_id)
        return None
    if not isinstance(row, dict) or now - row.get("at", 0) > RETENTION_SEC:
        return None
    return row


def _drop_old(now: float) -> None:
    for path in PEER_SAID_DIR.glob("*.json") if PEER_SAID_DIR.is_dir() else ():
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
            old = not isinstance(row, dict) or now - row.get("at", 0) > RETENTION_SEC
        except (OSError, ValueError):
            continue
        if old:
            path.unlink(missing_ok=True)
