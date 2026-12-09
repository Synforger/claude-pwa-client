"""The endpoint the screen reads to show the machine's load band while the machine is over the load line.

It answers what the load watch last wrote to its state file (`backend/machine_load/line_state.py`), as written, with
`line`, the load line it is measured against (the cores times the settings' `tab_ratio`, in cores of CPU), added. A file that is missing,
cannot be read or is older than `stale_minutes` says nothing about now, and the answer is `{"state": "unknown"}` alone.
The endpoint only reads: it measures nothing and never writes the file, which is the watch's.

The file hides the bundles of the tabs inside a boundary, since every tab reads it (`load_watch.py`). The screen is
the operator's, so such a bundle gets back its tab's name and tier from the backend's table of tabs; its working
folder and command are not in the file, and stay null.
"""
from __future__ import annotations

import time

from fastapi import APIRouter

from backend._common.state import sessions_meta
from backend.machine_load.bundle_mask import is_hidden_tab_entry
from backend.machine_load.line_config import read_line_config
from backend.machine_load.line_state import UNKNOWN, read_line_file
from backend.terminal.tab_tier import tab_tier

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
    top = written.get("top")
    named = {"top": [_named(entry) for entry in top]} if isinstance(top, list) else {}
    return {**written, **named, "line": cores * config.tab_ratio if is_number else None}


def _named(entry: object) -> object:
    """A bundle of the file with the name and tier of its tab, when the file hid them and the tab is still listed."""
    if not isinstance(entry, dict) or not is_hidden_tab_entry(entry) or entry.get("tab") not in sessions_meta:
        return entry
    return {**entry, "name": sessions_meta[entry["tab"]].title, "tier": tab_tier(entry["tab"])}
