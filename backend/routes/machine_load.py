"""The endpoint the screen reads to show the machine's load band while the machine is over the load line.

It answers what the load watch last wrote to its state file (`backend/machine_load/line_state.py`), as written, with
`line`, the load line it is measured against (the cores times the settings' `ratio`), added. A file that is missing,
cannot be read or is older than `stale_minutes` says nothing about now, and the answer is `{"state": "unknown"}` alone.
The endpoint only reads: it measures nothing and never writes the file, which is the watch's.
"""
from __future__ import annotations

import time

from fastapi import APIRouter

from backend.machine_load.line_config import read_line_config
from backend.machine_load.line_state import UNKNOWN, read_line_file

router = APIRouter()


@router.get("/machine-load")
def get_machine_load() -> dict:
    """What the load watch wrote with the load line added, or `{"state": "unknown"}` when it says nothing about now."""
    config, _ = read_line_config()
    written = read_line_file(config, now=time.time())
    if written is None:
        return {"state": UNKNOWN}
    cores = written.get("cores")
    is_number = isinstance(cores, (int, float)) and not isinstance(cores, bool)
    return {**written, "line": cores * config.ratio if is_number else None}
