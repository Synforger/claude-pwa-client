"""When each tab last landed, for the order of the conversation list.

A tab lands when its turn ends (the `Stop` hook; the turn a message from another tab opened counts, the turn of a
warm does not) and when the operator sends to it. The time is kept with the tab (`SessionDef.landed_at`), so a restart
keeps it, and the overview tells the open screens at once. This is not the record's last row
(`sleep/sleep_sensors.last_activity`), which moves with every row of the conversation and of its sub-agents except those
of a warm's turn that went as asked.
Called by `routes/hooks.py` and `terminal/routes.py`.
"""
from __future__ import annotations

import time

from backend._common.state import save_sessions_meta, sessions_meta, sessions_overview


def note_landed(session_id: str, *, at: float | None = None) -> bool:
    """Keep `at` (now when not given) as the time the tab landed and tell the screens. → False when there is no such
    tab."""
    meta = sessions_meta.get(session_id)
    if meta is None:
        return False
    meta.landed_at = time.time() if at is None else at
    save_sessions_meta()
    sessions_overview.notify()
    return True
