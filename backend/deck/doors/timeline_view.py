"""The timeline of the page of a row as the JSON the door answers: what was done, decided and answered in the row and under it, newest first, each with its time in Japan time
(`+09:00`), its row, the words and the references to what was made. Reads only. Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

from typing import Any

from backend.deck.refused import Refused
from backend.deck.rules.timeline_entries import TimelineEntry
from backend.deck.rules.work_log import JAPAN_TIME
from backend.deck.service import read_service
from backend.deck.store.deck_database import DeckDatabase


def read_timeline(database: DeckDatabase, item_id: int) -> list[dict[str, Any]]:
    """The entries of the page of the row `item_id`, newest first. Raises `Refused(["not_found"])`."""
    entries = read_service.timeline_under(database, item_id)
    if entries is None:
        raise Refused(["not_found"])
    return [timeline_json(entry) for entry in entries]


def timeline_json(entry: TimelineEntry) -> dict[str, Any]:
    return {"at": entry.at.astimezone(JAPAN_TIME).isoformat(timespec="seconds"), "kind": entry.kind.value, "item_id": entry.item_id,
            "title": entry.title, "line": entry.line, "refs": list(entry.refs)}
