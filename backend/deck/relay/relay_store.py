"""The calls this machine carried to the machine that keeps a book, written down so that machine can ask back.

A call that writes a book of the other machine carries the operator's words, or is the operator's own write from the screen. The other machine cannot tell from the
connection alone that this machine sent it: a tab here that sets the address of the call could post the same body. So before the call goes out this machine writes it down
(the caller, the book, the door, the words), and the other machine asks `GET /agent-messages/deck/relayed/<relay id>` before it writes anything and goes on only when
every field is the same. One file each, `<relay id>.json` in `relayed_dir()`, with the machine it was written for (`peer`, never answered). A row is dropped `RETENTION_SEC`
after it was written.

Used by `relay_send.py` (writes and forgets) and `routes/deck_peer.py` (the door that answers).
"""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from pathlib import Path

from backend._common import paths
from backend._common.state import atomic_write_text

logger = logging.getLogger(__name__)

def relayed_dir() -> Path:
    """The folder of the rows (read through `paths.DATA_DIR` when used, so that a test that moves the data folder moves it too)."""
    return paths.DATA_DIR / "deck_relayed"


# A call is carried and asked back within a minute; a row is kept this long all the same, for a slow machine.
RETENTION_SEC = 3600
# What a relay id looks like (`relay_send` makes it with uuid4().hex), so that an id from a call names no other file.
_ID = re.compile(r"[0-9a-f]{32}")
# What the door answers with: everything the other machine compares.
ANSWER_FIELDS = ("relay_id", "book", "method", "path", "query", "body", "caller", "operator_words")


def is_relay_id(value: object) -> bool:
    """Whether `value` looks like a relay id (32 lower-case hex digits)."""
    return isinstance(value, str) and _ID.fullmatch(value) is not None


def keep(relay_id: str, *, peer: str, call: dict[str, Any], now: float | None = None) -> None:
    """Write down the call `relay_id` (its `ANSWER_FIELDS` in `call`), and drop the rows past `RETENTION_SEC`. Raises OSError when it cannot be written
    (= the call must not go out when it cannot be confirmed)."""
    now = time.time() if now is None else now
    _drop_old(now)
    row = {"relay_id": relay_id, "peer": peer, **{field: call.get(field) for field in ANSWER_FIELDS if field != "relay_id"}, "at": now}
    folder = relayed_dir()
    folder.mkdir(parents=True, exist_ok=True)
    atomic_write_text(folder / f"{relay_id}.json", json.dumps(row, ensure_ascii=False, indent=2))


def forget(relay_id: str) -> None:
    """Drop the row of a call that never left (the other machine could not be reached): there is nothing to ask back."""
    if is_relay_id(relay_id):
        (relayed_dir() / f"{relay_id}.json").unlink(missing_ok=True)


def read(relay_id: str, now: float | None = None) -> dict | None:
    """The row written for `relay_id`, or None when there is none, it is past `RETENTION_SEC`, or it cannot be read."""
    if not is_relay_id(relay_id):
        return None
    now = time.time() if now is None else now
    try:
        row = json.loads((relayed_dir() / f"{relay_id}.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        logger.warning("the call %s carried to another machine could not be read", relay_id)
        return None
    if not isinstance(row, dict) or now - row.get("at", 0) > RETENTION_SEC:
        return None
    return row


def _drop_old(now: float) -> None:
    folder = relayed_dir()
    for path in folder.glob("*.json") if folder.is_dir() else ():
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
            old = not isinstance(row, dict) or now - row.get("at", 0) > RETENTION_SEC
        except (OSError, ValueError):
            continue
        if old:
            path.unlink(missing_ok=True)
