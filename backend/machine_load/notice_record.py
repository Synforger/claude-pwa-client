"""Keeps which heavy bundles the load watch told about and when, for `load_watch.py`, in the client's data folder
(`load_notices.json`), so that a restart of the backend does not tell a bundle again within `notify_minutes`.

A bundle is named by its process group and its first process (`<group id>:<pid>`), which stay the same while it runs
and are not used again by another bundle soon after. Each entry is `{"count": N, "last_at": <epoch seconds>}`. An entry
whose last notice is older than `KEEP_SEC` is forgotten. A file that is missing or cannot be read is an empty record.
"""
from __future__ import annotations

import json
from pathlib import Path

from backend._common import paths
from backend._common.state import atomic_write_text
from backend.machine_load.bundles import Bundle

#: The file name in the client's data folder
RECORD_NAME = "load_notices.json"
#: How long a bundle's notices are remembered after the last one
KEEP_SEC = 24 * 3600.0


def record_path() -> Path:
    """The record's file."""
    return paths.DATA_DIR / RECORD_NAME


def bundle_key(bundle: Bundle) -> str:
    """The name of a bundle in the record."""
    return f"{bundle.group_id}:{bundle.first.pid}"


def load_notices(now: float) -> dict[str, dict]:
    """The record, without the entries older than `KEEP_SEC` before `now`."""
    try:
        record = json.loads(record_path().read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return {}
    if not isinstance(record, dict):
        return {}
    return {key: entry for key, entry in record.items()
            if isinstance(entry, dict) and isinstance(entry.get("count"), int)
            and isinstance(entry.get("last_at"), (int, float)) and now - entry["last_at"] < KEEP_SEC}


def save_notices(record: dict[str, dict]) -> None:
    """Write the record whole. Raises `OSError` when it cannot be written."""
    path = record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(record, sort_keys=True))
