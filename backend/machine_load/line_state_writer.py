"""Writes the state file of the load line (`line_state.STATE_FILE`), for the load watch (`load_watch.py`), the only
writer. The readers (`line_state.read_line_state`, the hooks and entry points of the agents) only read it.

The file is written to a temporary file in the same folder and moved over the old one, so a reader sees the old file
or the new one, never half of one.
"""
from __future__ import annotations

import json
from pathlib import Path

from backend._common.state import atomic_write_text
from backend.machine_load.line_state import state_path


def save_line_state(machine: dict, state: str, *, root: Path | None = None) -> Path | None:
    """Write `machine` (what `machine_now.read_machine` returns, with `at`) with its `state`. → the file written; None
    without a platform root (`root`, `$AGENT_PLATFORM_ROOT` when it is not given). Raises `OSError` when it cannot be
    written."""
    path = state_path(root)
    if path is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps({**machine, "state": state}, ensure_ascii=False))
    return path
