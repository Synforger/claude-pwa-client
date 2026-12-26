"""The count of a done's stretches asked of the machine of the tab that took the row up (`docs/reference/deck.md`,
"着手で見積もり、 済で実績"). A row of a book kept here can be taken up by a tab of the other machine
(`<machine>:<tab id>`), whose conversation records, price table and yardstick are there: that machine counts
(`routes/deck_peer.py`) and answers numbers and reason codes, nothing of a record.

Writes the body that goes out and reads the one that comes in. Used by `doors/actual_fill.py` (from the worker thread a
done runs in) and `routes/deck_peer.py`.
"""
from __future__ import annotations

import asyncio

from backend._common import config as _config
from backend._common.errors import raise_error
from backend.deck.rules.actual_counted import ActualCounted
from backend.deck.rules.actual_span import WorkSpan
from backend.deck.rules.dates import parse_time
from backend.peers.peer_call import call_peer

ACTUALS_PATH = "/agent-messages/deck/actuals"
#: Less than the 30 seconds a done carried from the other machine waits for this one (`relay/relay_send.py`).
ACTUALS_TIMEOUT_SEC = 20.0


def ask(machine: str, spans: list[WorkSpan], holder: str | None) -> ActualCounted:
    """What `machine` counts for the stretches `spans` of its tabs, for a row the tier `holder` holds. A machine that does
    not give it is a `blocked` count that names it. Blocking, and not for a thread that runs an event loop."""
    peer = _config.AGENT_MESSAGE_PEERS.get(machine)
    if peer is None:
        return ActualCounted(blocked=f"machine_unreachable:{machine}")
    body = {"holder": holder, "spans": [{"tab": span.tab, "start": span.start.isoformat(), "end": span.end.isoformat()} for span in spans]}
    reply = asyncio.run(call_peer(machine, peer, ACTUALS_PATH, body, timeout=ACTUALS_TIMEOUT_SEC))
    if reply.status == 404 and not isinstance(reply.body.get("detail"), dict):
        return ActualCounted(blocked=f"machine_version_old:{machine}")
    counted = ActualCounted.from_json(reply.body) if reply.status == 200 else None
    return counted if counted is not None else ActualCounted(blocked=f"machine_unreachable:{machine}")


def request_of(body: dict) -> tuple[list[WorkSpan], str | None]:
    """The stretches and the holder a body of `ask` names, or a 400 `deck_peer_bad_actuals` for one that is not it."""
    rows, holder = body.get("spans"), body.get("holder")
    if isinstance(rows, list) and (holder is None or isinstance(holder, str)):
        spans = [_span_of(row) for row in rows]
        if all(span is not None for span in spans):
            return spans, holder
    raise_error(400, "deck_peer_bad_actuals", "相手の機械から届いた区間の形が正しくありません")


def _span_of(row: object) -> WorkSpan | None:
    if not isinstance(row, dict) or not all(isinstance(row.get(name), str) and row[name] for name in ("tab", "start", "end")):
        return None
    start, end = parse_time(row["start"]), parse_time(row["end"])
    return None if start is None or end is None else WorkSpan(row["tab"], start, end)
