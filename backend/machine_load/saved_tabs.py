"""Reads the names, tiers and parents of the tabs from the tab list the backend saves (`session_meta.json`), for
`tabs capacity` and the load watch. Reads the file only and asks the backend nothing, so it works while the backend
is down; the backend writes the file whole, so a read never sees half of it.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from backend._common import paths


@dataclass(frozen=True)
class SavedTab:
    """One tab of the saved list: its title, the tier its claude last started in (None when unknown), the tab that
    started it (None when none did) and whether it is a child tab."""
    title: str
    tier: str | None
    parent_id: str | None
    is_child: bool


def read_saved_tabs() -> dict[str, SavedTab]:
    """Each saved tab's id → the tab; empty when the file is missing or cannot be read."""
    try:
        rows = json.loads(paths.SESSION_META_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return {}
    if not isinstance(rows, list):
        return {}
    return {row["id"]: SavedTab(title=str(row.get("title") or row["id"]), tier=row.get("tier"),
                                parent_id=row.get("parent_id"), is_child=bool(row.get("child")))
            for row in rows if isinstance(row, dict) and isinstance(row.get("id"), str)}
