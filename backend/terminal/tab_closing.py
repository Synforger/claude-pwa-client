"""Closes a tab: ends what runs in it and takes it out of the table. Called by `DELETE /sessions/{id}` (`routes/sessions.py`) and by
the closing of a tier (`tier_close/tab_closer.py`), which differ only in what happens to a child tab's memo.

The caller holds the tab's `spawn_lock`, so that a terminal being started for the tab is waited for and none starts after.
"""
from __future__ import annotations

import asyncio
import logging

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend._common.state import release_forks_of, session_tmp_files, unregister_session
from backend.terminal import input_ready
from backend.terminal.child_folder import clear_child_folder
from backend.terminal.runner import kill_tmux_session, pty_sessions
from backend.terminal.tab_stop import stop_tab

logger = logging.getLogger(__name__)


async def close_tab(session_id: str, *, clear_child_memo: bool) -> None:
    """End what runs in the tab, then take it out of the table; a stop that failed does not keep it there. A child's memo and
    top page are cleared with `clear_child_memo` (closing a child ends the work it was opened for); a tab's memo otherwise stays,
    in the agent's own folder beside the tab's other pages."""
    try:
        if not await stop_tab(session_id):
            # a closed tab leaves no terminal behind, even when its claude could not be ended
            await asyncio.to_thread(kill_tmux_session, session_id)
        pty_sessions.pop(session_id, None)
        jsonl_watcher.unregister(session_id)
    except Exception:  # noqa: BLE001 - a kill that failed leaves a ghost tab in the table; it is logged, and the tab is closed anyway
        logger.warning("session cleanup failed for %s", session_id, exc_info=True)
    input_ready.forget(session_id)    # after the stop: a launch may set the mark while the tab stops
    if clear_child_memo:
        clear_child_folder(session_id)
    for path in session_tmp_files.pop(session_id, []):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.debug("tmp file unlink failed: %s", path, exc_info=True)
    release_forks_of(session_id)    # its forks go up to its parent, and a tier tab's mark with them
    unregister_session(session_id)
