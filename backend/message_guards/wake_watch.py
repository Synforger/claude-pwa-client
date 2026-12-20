"""Writes one line to the log when a sender wakes many tabs within a short time (`wake_burst.py`). Nothing is refused or
delayed: the line is what is counted before deciding whether to stop such a run.

Called by `routes/agent_messages.py` after a message was delivered. The line of a ticket's pass does not come here.
"""
from __future__ import annotations

import logging
import time

from backend._common.state import sessions_meta
from backend.message_guards.wake_burst import BURST_WINDOW_SEC, WakeBurst

logger = logging.getLogger(__name__)

wake_burst = WakeBurst()
# The marks of an answer whose message woke nobody: kept for a stopped tab, kept for a machine that does not answer, or
# typed already.
_NOT_WOKEN_MARKS = ("kept", "outbox", "duplicate")


def count_wake(sender: str, receiver: str, answer: dict) -> None:
    """Count the delivery of a message from `sender` to `receiver` that answered `answer`, and write the line when it
    makes a burst. `own_children` is how many of the burst's receivers are the sender's own child tabs."""
    if not answer.get("ok") or any(answer.get(mark) for mark in _NOT_WOKEN_MARKS):
        return
    receivers = wake_burst.add(sender, receiver, time.monotonic())
    if receivers is None:
        return
    children = [tab for tab in receivers
                if (meta := sessions_meta.get(tab)) is not None and meta.child and meta.parent_id == sender]
    logger.info("agent message burst: sender=%s tabs=%d window_sec=%d own_children=%d receivers=%s", sender,
                len(receivers), BURST_WINDOW_SEC, len(children), ",".join(receivers))
