"""The operator's decisions of a proposal this machine carried to another machine, written down so that machine can ask back.

The operator decides, takes back or confirms on the screen of this machine a proposal (or a row) that the other machine keeps. This machine
carries the decision there (`deck/doors/peer_carry.py`). The other machine cannot tell from the connection alone that this machine
wrote it: a tab of that machine, or a tab here that sets the address of the call, could post the same body, and a decision is the
operator's word. So before it writes anything it asks `GET /agent-messages/deck/decided/<decision id>`, and this machine answers from what it wrote down
here, before the decision went out: the kind of decision, the book, the proposal, the entry or the row, and the operator's sentence.
One file each, `<decision id>.json` in `PEER_DECIDED_DIR`, and the machine it was written for (`peer`, never answered). A row is dropped
`RETENTION_SEC` after it was written (a decision is carried at once, and answered for in the same minute).

Used by `deck/doors/peer_carry.py` (writes and forgets) and `routes/deck_peer.py` (the door that answers).
"""
from __future__ import annotations

import json
import logging
import re
import time

from backend._common.paths import PEER_DECIDED_DIR
from backend._common.state import atomic_write_text

logger = logging.getLogger(__name__)

# A decision is carried and asked back within a minute; a row is kept this long all the same, for a slow machine.
RETENTION_SEC = 3600
# What a decision id looks like (`peer_carry` makes it with uuid4().hex), so that an id from a call names no other file.
_ID = re.compile(r"[0-9a-f]{32}")
# The kinds of decision there are: the whole proposal, one entry of it, taking it back, and confirming a row of no proposal.
KINDS = ("decide", "entry", "withdraw", "confirm")
# The fields the door answers with.
ANSWER_FIELDS = ("decision_id", "kind", "book", "proposal", "entry", "item", "note")


def keep(decision_id: str, *, peer: str, kind: str, book: str, proposal: int | None, entry: int | None, item: int | None, note: str, now: float | None = None) -> None:
    """Write down the decision `decision_id`, and drop the rows that are past `RETENTION_SEC`. Raises OSError when it cannot be written
    (= the decision must not go out when it cannot be confirmed)."""
    now = time.time() if now is None else now
    _drop_old(now)
    row = {"decision_id": decision_id, "peer": peer, "kind": kind, "book": book, "proposal": proposal, "entry": entry, "item": item, "note": note, "at": now}
    PEER_DECIDED_DIR.mkdir(parents=True, exist_ok=True)
    atomic_write_text(PEER_DECIDED_DIR / f"{decision_id}.json", json.dumps(row, ensure_ascii=False, indent=2))


def forget(decision_id: str) -> None:
    """Drop the row of a decision that never left (the other machine could not be reached): there is nothing to ask back."""
    if _ID.fullmatch(decision_id):
        (PEER_DECIDED_DIR / f"{decision_id}.json").unlink(missing_ok=True)


def read(decision_id: str, now: float | None = None) -> dict | None:
    """The row written for `decision_id`, or None when there is none, it is past `RETENTION_SEC`, or it cannot be read."""
    if not _ID.fullmatch(decision_id):
        return None
    now = time.time() if now is None else now
    try:
        row = json.loads((PEER_DECIDED_DIR / f"{decision_id}.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        logger.warning("the decision %s carried to another machine could not be read", decision_id)
        return None
    if not isinstance(row, dict) or now - row.get("at", 0) > RETENTION_SEC:
        return None
    return row


def _drop_old(now: float) -> None:
    for path in PEER_DECIDED_DIR.glob("*.json") if PEER_DECIDED_DIR.is_dir() else ():
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
            old = not isinstance(row, dict) or now - row.get("at", 0) > RETENTION_SEC
        except (OSError, ValueError):
            continue
        if old:
            path.unlink(missing_ok=True)
