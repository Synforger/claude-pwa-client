"""What this machine keeps of the moves it has run, in one file of its state folder (`deck_merge.json`): for each setting key the run that was made and its result (so the same setting is
never run twice), the map of old numbers to new ones of each move that was applied (what `GET /deck/merge-map` reads), and for a setting whose run could not be made yet (the other machine did
not answer) why and when it was tried last. Read and written by the one task that runs the moves, and read by the door. Used by `doors/merge_on_start.py` and `routes/deck_merge_map.py`.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from backend._common import paths
from backend._common.state import atomic_write_text

FILE_NAME = "deck_merge.json"


def default_path() -> Path:
    return paths.DATA_DIR / FILE_NAME


class MergeState:
    """Open it with `MergeState(path)`; every call reads the file again (the door and the task do not share a copy) and a write puts the file in place whole."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or default_path()
        self._lock = threading.Lock()

    def read(self) -> dict[str, Any]:
        """`{runs: {key: run}, applied: [move], pending: {key: why}}`; empty when nothing is kept or the file cannot be read."""
        empty: dict[str, Any] = {"runs": {}, "applied": [], "pending": {}}
        try:
            found = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return empty
        return {**empty, **found} if isinstance(found, dict) else empty

    def has_run(self, key: str) -> bool:
        return key in self.read()["runs"]

    def applied_move(self, machine: str, book: str, into: str) -> dict[str, Any] | None:
        """The applied move of `book` of `machine` into `into`, `None` when there is none."""
        return next((move for move in self.read()["applied"] if (move["machine"], move["book"], move["into"]) == (machine, book, into)), None)

    def keep_run(self, key: str, run: dict[str, Any], applied: dict[str, Any] | None = None) -> None:
        """Write down the run of the setting `key` (and the move, when it was applied), and forget why it was waiting."""
        with self._lock:
            state = self.read()
            state["runs"][key] = run
            state["pending"].pop(key, None)
            if applied is not None:
                state["applied"].append(applied)
            self._write(state)

    def keep_pending(self, key: str, why: dict[str, Any]) -> None:
        with self._lock:
            state = self.read()
            state["pending"][key] = why
            self._write(state)

    def _write(self, state: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(self._path, json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True))
