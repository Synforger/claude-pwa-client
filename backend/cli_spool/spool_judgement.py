"""What to do with a kept message: whether a file is a message, how long it waits, and what an answer of the delivery
comes to. No file, no network; standard library only, because the `tabs` command reads it too.

Used by `spool_store.py`, `spool_redeliver.py` and `spool_patrol.py`.
"""
from __future__ import annotations

# How long a message is kept for a backend that does not take it (= then it is dropped and its sender is told).
EXPIRY_SEC = 72 * 3600
# The two kinds of message `tabs` keeps: the report of a child to its parent, and a message to another tab.
REPORT = "report"
SEND = "send"
KINDS = (REPORT, SEND)
# What a delivery came to.
DELIVERED = "delivered"      # typed, kept for the tab, queued or handed to the outbox of another machine: delete the file
UNCONFIRMED = "unconfirmed"  # typed, but its arrival was not seen: delete the file (the id counts as delivered)
TRY_LATER = "try_later"      # not delivered for a reason that passes: keep the file for the next look
REFUSED = "refused"          # refused for good: delete the file and tell the sender
# The codes the backend answers with, written out again here because `tabs` imports this file without the backend's
# dependencies (`test_the_codes_of_the_judgement_are_the_codes_the_backend_answers_with` finds each one in the backend).
UNCONFIRMED_CODE = "agent_message_unconfirmed"
TEMPORARY_CODES = frozenset({
    "agent_message_not_sent",              # an error before anything was typed (also the stop of the backend)
    "agent_message_check_failed",          # the guard's judgement did not run
    "agent_message_receiver_not_running",
    "agent_message_receiver_not_ready",
    "agent_message_not_taken",
    "agent_message_in_flight",             # the same id is being delivered now
})
_FIELDS = {"message_id": str, "kind": str, "from": str, "to": str, "text": str, "hands_work": bool,
           "created_at": (int, float)}


def is_message(entry: object) -> bool:
    """Whether `entry` (a parsed file) has every field of a kept message with the type it needs."""
    return (isinstance(entry, dict) and entry.get("kind") in KINDS
            and all(isinstance(entry.get(name), kinds) for name, kinds in _FIELDS.items())
            and bool(entry["message_id"]) and bool(entry["from"]) and bool(entry["to"]))


def is_expired(entry: dict, now: float) -> bool:
    """Whether the message was kept longer than `EXPIRY_SEC`."""
    return now - entry["created_at"] > EXPIRY_SEC


def outcome_of_refusal(code: str | None) -> str:
    """What a delivery that raised the error `code` came to: the message may have arrived (`UNCONFIRMED`), the cause
    passes with time (`TRY_LATER`), or it will never be taken (`REFUSED`)."""
    if code == UNCONFIRMED_CODE:
        return UNCONFIRMED
    return TRY_LATER if code in TEMPORARY_CODES else REFUSED


def outcome_of_answer(answer: dict) -> str:
    """What a delivery that answered without raising came to: `DELIVERED` when it says `ok`, else `TRY_LATER`."""
    return DELIVERED if answer.get("ok") else TRY_LATER
