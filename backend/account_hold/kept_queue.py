"""The queue of messages kept for a tab (`SessionDef.kept_messages` with its `kept_senders` and `kept_times`), read and
changed in one place so that the three lists stay in step: what is kept, who sent it and when it was kept.

Judgement only on the tab's definition, nothing is saved here: the callers save after they change the queue.

Used by `hold_mail.py` (keeping) and `hold_resume.py` (handing over).
"""
from __future__ import annotations

from backend._common.state import SessionDef


def _match_lengths(meta: SessionDef, now: float) -> None:
    """Make `kept_senders` and `kept_times` as long as `kept_messages` (a queue written by an older version, or set
    by hand, may have none)."""
    count = len(meta.kept_messages)
    meta.kept_senders[:] = (meta.kept_senders + [None] * count)[:count]
    meta.kept_times[:] = (meta.kept_times + [now] * count)[:count]


def append(meta: SessionDef, text: str, sender: str | None, now: float) -> None:
    """Put `text` (a message in its envelope) after the ones kept before it, with its sender (None for the client's
    own notice) and the time it is kept."""
    _match_lengths(meta, now)
    meta.kept_messages.append(text)
    meta.kept_senders.append(sender)
    meta.kept_times.append(now)


def head_sender(meta: SessionDef) -> str | None:
    """The sender of the first kept message, None when it has none or the queue is empty."""
    return meta.kept_senders[0] if meta.kept_senders else None


def head_kept_at(meta: SessionDef, now: float) -> float:
    """When the first kept message was kept (`now` when that was not written down)."""
    return meta.kept_times[0] if meta.kept_times else now


def pop_head(meta: SessionDef, now: float) -> None:
    """Take the first kept message off the queue, with what goes with it, and the mark of its typing."""
    _match_lengths(meta, now)
    for queue in (meta.kept_messages, meta.kept_senders, meta.kept_times):
        if queue:
            queue.pop(0)
    meta.kept_head_typed = None
