"""Where the load watch keeps the machine's state against the load line, and how a reader takes that state, for
`tabs capacity` and the load watch.

The load watch is the one place that decides the state: once a minute it measures the machine and writes the state
file `$AGENT_PLATFORM_ROOT/state/platform/load-line.json` (`STATE_FILE`): what `machine_now.read_machine` returns
(`at`, when it measured, ISO 8601 with its offset, and the load and the bundles) plus `state`:

    under    the machine is under the line
    narrow   the 1-minute load is over the line, but the tabs' own load is not: one heavy run at a time
    stop     the tabs' own load is over the line, or the memory pressure is at `pressure_stop`: no new heavy run

Every other reader only reads the file. A file that is missing, cannot be parsed, holds another state or is older
than `stale_minutes` gives `unknown`: a stale file says nothing about now, and the watch is the most likely to stall
while the machine is overloaded.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from backend.machine_load.line_config import LineConfig, platform_root

#: The state file, from the platform root
STATE_FILE = Path("state/platform/load-line.json")
#: The states the watch writes
STATES = ("under", "narrow", "stop")
#: What a reader gives when the file says nothing about now
UNKNOWN = "unknown"


def state_path(root: Path | None = None) -> Path | None:
    """The state file under `root` (`$AGENT_PLATFORM_ROOT` when it is not given); None without a platform root."""
    root = root if root is not None else platform_root()
    return None if root is None else root / STATE_FILE


def read_line_file(config: LineConfig, *, now: float, root: Path | None = None) -> dict | None:
    """What the watch wrote, as written, while it says something about now; None when the file is missing, cannot
    be read, holds no known state or was written `config.stale_minutes` or more before `now` (epoch seconds)."""
    path = state_path(root)
    if path is None:
        return None
    try:
        written = json.loads(path.read_text(encoding="utf-8"))
        at = datetime.fromisoformat(written["at"]).timestamp()
        state = written["state"]
    except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError):
        return None
    if state not in STATES or now - at >= config.stale_minutes * 60:
        return None
    return written


def read_line_state(config: LineConfig, *, now: float, root: Path | None = None) -> str:
    """The state the watch wrote (one of `STATES`), or `UNKNOWN` when `read_line_file` gives nothing."""
    written = read_line_file(config, now=now, root=root)
    return UNKNOWN if written is None else written["state"]
