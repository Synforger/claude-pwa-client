"""Reads and writes the watchdog's state file (JSON). Called by watch_run."""
from __future__ import annotations

import json
import os
from pathlib import Path

from backend.watchdog.watch_state import WatchState

_STALLED_KEY = "stalled_since"
_KICKED_KEY = "kicked_at"


def load_state(path: Path) -> WatchState:
    """The state in `path`; a file that is missing, broken or of another shape is no state."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return WatchState()
    if not isinstance(raw, dict):
        return WatchState()
    return WatchState(stalled_since=_seconds(raw.get(_STALLED_KEY)), kicked_at=_seconds(raw.get(_KICKED_KEY)))


def save_state(path: Path, state: WatchState) -> None:
    """Keep `state` in `path`, replacing the file whole; an empty state removes the file."""
    if state.is_empty:
        path.unlink(missing_ok=True)
        return
    body: dict[str, float] = {}
    if state.stalled_since is not None:
        body[_STALLED_KEY] = state.stalled_since
    if state.kicked_at is not None:
        body[_KICKED_KEY] = state.kicked_at
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    scratch.write_text(json.dumps(body), encoding="utf-8")
    os.replace(scratch, path)


def _seconds(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)
