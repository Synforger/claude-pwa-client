"""Brings the standing rows of the books to the words they are made with now, once, when the backend starts (the way
`stray_standing.py` hides the strays: a marker file `deck_standing_words.json` in the data folder is placed when it has run).
The goal of the one-off errands and the tab projects take the new title, and the goal becomes `provisional` (`service/
standing_words_service.py`). Before a book is written, the day's copy of its file is made when the day has none. A run that
failed is logged by its kind and the backend goes on; the marker is placed only when every book was looked through. The log holds
counts and row numbers, never a title. Called by `main.py` (`rename_on_start`).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from backend._common import paths
from backend.deck.doors import deck_wake
from backend.deck.doors.open_books import database_of
from backend.deck.service import standing_words_service
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.daily_backup import copy_path, take_daily_copy
from backend.deck.vocabulary import WriterKind
from backend.deck.writer import Writer

logger = logging.getLogger(__name__)

MARKER_NAME = "deck_standing_words.json"
CLIENT_WRITER = Writer(WriterKind.TAB, "client")


def marker_path() -> Path:
    return paths.DATA_DIR / MARKER_NAME


async def rename_on_start(after: asyncio.Task | None = None) -> None:
    """The move as the backend's start runs it, beside the other work: nothing when the marker is there. `after` is the hiding of
    the strays, which writes to the same books and takes the same day's copy, so it finishes first."""
    if marker_path().is_file():
        return
    if after is not None:
        await asyncio.wait({after})
    try:
        changed = await asyncio.to_thread(rename_standing_rows)
    except Exception as error:
        logger.error("deck standing words: not moved (%s)", type(error).__name__)
        return
    await asyncio.to_thread(_place_marker, changed)


def rename_standing_rows() -> dict[str, list[int]]:
    """Bring the standing rows of every declared book to the words of now. → the numbers changed, by book name."""
    changed: dict[str, list[int]] = {}
    for book in read_declarations().books:
        if not book.database_file.is_file():
            continue
        database = database_of(book)
        path = Path(database.path)
        if not copy_path(path, database.today()).is_file():
            take_daily_copy(path, database.today())
        rows = standing_words_service.bring_to_new_words(database, CLIENT_WRITER)
        if rows:
            changed[book.name] = rows
            deck_wake.changed(book.name)
            logger.warning("deck standing words moved: book=%s count=%d ids=%s", book.name, len(rows), rows)
    return changed


def _place_marker(changed: dict[str, list[int]]) -> None:
    """Write the marker (through a file of its own and a rename, so a reader never sees half of it)."""
    path = marker_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    scratch.write_text(json.dumps({"moved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "changed": changed},
                                  indent=1), encoding="utf-8")
    os.replace(scratch, path)
