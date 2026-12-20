"""Keeps two features of the client from working on the same tab at once: the account fallback and the limit resume
each look at tabs on their own interval and may both find the same tab wanting a hand. A tab is claimed for the
length of one piece of work; a feature that finds it claimed leaves it for its next look.

Used by `account_fallback/fallback_patrol.py`, `limit_resume/resume_patrol.py` and the routes and tier accounts that
write a tab's account.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Iterator

# The tabs being worked on. The patrols claim on the event loop and the settings doors from a worker thread, so the
# look and the claim are one step under a lock.
_claimed: set[str] = set()
_lock = threading.Lock()


@contextmanager
def claimed(session_id: str) -> Iterator[bool]:
    """Claim the tab for the body of the `with`; yields False (and claims nothing) when it is claimed already."""
    with _lock:
        mine = session_id not in _claimed
        if mine:
            _claimed.add(session_id)
    if not mine:
        yield False
        return
    try:
        yield True
    finally:
        with _lock:
            _claimed.discard(session_id)
