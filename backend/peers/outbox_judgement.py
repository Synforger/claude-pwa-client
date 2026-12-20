"""What to do with a kept message, given what the other machine answered when it was sent again: no file, no network.

Used by `outbox_flush.py`.
"""
from __future__ import annotations

from backend.peers.peer_call import PeerReply
from backend.peers.seen_message_ids import MAY_HAVE_ARRIVED_CODE

# How long a message is kept for a machine that does not come back (= then it is dropped, and its sender is told).
EXPIRY_SEC = 72 * 3600
# What a send again came to.
DELIVERED = "delivered"          # the other machine took it (or had it already)
REFUSED = "refused"              # the other machine answered that it will never take it: delete it
NOT_REACHED = "not_reached"      # no answer: the machine is down again, so nothing else is sent to it now
UNCONFIRMED = "unconfirmed"      # it typed the message and could not tell that it arrived: it may be there, so it is not sent again
TRY_LATER = "try_later"          # it answered that it cannot take it now: keep it
# Only these answers are final, with the one that says the message may have arrived. 409 (the tab is not ready, the same
# message is in flight) and 5xx pass with time.
_REFUSAL_STATUSES = (400, 403, 404)
UNKNOWN_RECEIVER = "agent_message_unknown_receiver"
# Why the operator's words did not go when the other machine's answer does not say (= it is a backend from before they
# could travel, and took the message without them).
OPERATOR_SAID_OTHER_MACHINE = "other_machine"


def verdict(reply: PeerReply) -> str:
    """What a send again of a kept message came to."""
    if reply.status is None:
        return NOT_REACHED
    if reply.status == 200:
        return DELIVERED
    detail = reply.body.get("detail")
    if isinstance(detail, dict) and detail.get("code") == MAY_HAVE_ARRIVED_CODE:
        return UNCONFIRMED
    return REFUSED if reply.status in _REFUSAL_STATUSES else TRY_LATER


def words_taken(body: dict, sent: bool) -> dict:
    """What the sender is told of the operator's words, from the other machine's answer `body`: its `operator_said` (a
    bool) and, when it left them out, its `operator_said_left_out`. An answer with no bool is a backend that cannot take
    them: False, and `other_machine` when words were `sent`."""
    taken = body.get("operator_said")
    if isinstance(taken, bool):
        left_out = body.get("operator_said_left_out")
        return {"operator_said": taken, **({"operator_said_left_out": left_out} if isinstance(left_out, str) else {})}
    return {"operator_said": False, **({"operator_said_left_out": OPERATOR_SAID_OTHER_MACHINE} if sent else {})}


def is_expired(entry: dict, now: float) -> bool:
    """Whether a kept message was kept longer than `EXPIRY_SEC`."""
    return now - entry.get("kept_at", now) > EXPIRY_SEC


def refusal_of(reply: PeerReply) -> tuple[str, str]:
    """The code and the words with which the other machine refused a message."""
    detail = reply.body.get("detail") if isinstance(reply.body.get("detail"), dict) else {}
    return detail.get("code") or f"http_{reply.status}", detail.get("message") or f"HTTP {reply.status}"
