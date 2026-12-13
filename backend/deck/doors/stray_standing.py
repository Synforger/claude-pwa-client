"""Hides the stray standing rows of the books, once, when the backend starts (the way `ticket_mover.py` moves the tickets:
a marker file `deck_stray_standing_hidden.json` in the data folder is placed when it has run). A stray is a standing row of a
tier whose agent this machine does not have, that nobody ever touched (`rules/stray_standing.py`): the tests of an earlier
client wrote such rows for invented agents into a real book. A row is not removed (the events of a row are only added, never
deleted): it is marked `hidden_at` and the lists leave it out. Before a book is marked, the day's copy of its file is made when
the day has none, so the rows as they were can be read back from `backups/`. The log holds counts and row numbers, never a title.
Called by `main.py` (`hide_on_start`).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from backend._common import config as _config
from backend._common import paths
from backend.deck.doors import deck_wake
from backend.deck.doors.open_books import database_of
from backend.deck.rules.stray_standing import stray_ids
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.daily_backup import copy_path, take_daily_copy
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.stray_standing_rows import book_rows, hide_rows

logger = logging.getLogger(__name__)

MARKER_NAME = "deck_stray_standing_hidden.json"


def marker_path() -> Path:
    return paths.DATA_DIR / MARKER_NAME


def machine_agents() -> frozenset[str]:
    """The ids of the agents of this machine's configuration."""
    agents = _config.get_config().get("agents")
    return frozenset(agents) if isinstance(agents, dict) else frozenset()


async def hide_on_start() -> None:
    """The hiding as the backend's start runs it, beside the other work: nothing when the marker is there. A failure is logged by
    its kind and the backend goes on; the marker is placed only when every book was looked through."""
    if marker_path().is_file():
        return
    try:
        hidden = await asyncio.to_thread(hide_strays)
    except Exception as error:
        logger.error("deck stray standing rows: not hidden (%s)", type(error).__name__)
        return
    await asyncio.to_thread(_place_marker, hidden)


def hide_strays(agents: frozenset[str] | None = None) -> dict[str, list[int]]:
    """Hide the stray standing rows of every declared book. → the numbers hidden, by book name."""
    known = agents if agents is not None else machine_agents()
    hidden: dict[str, list[int]] = {}
    for book in read_declarations().books:
        if not book.database_file.is_file():
            continue
        database = database_of(book)
        strays = stray_ids(book_rows(database), known)
        if not strays:
            continue
        _copy_first(database)
        hide_rows(database, strays)
        hidden[book.name] = strays
        deck_wake.changed(book.name)
        logger.warning("deck stray standing rows hidden: book=%s count=%d ids=%s", book.name, len(strays), strays)
    return hidden


def _copy_first(database: DeckDatabase) -> None:
    """Make the day's copy of the file when the day has none (a copy made earlier today already holds the rows)."""
    path = Path(database.path)
    if not copy_path(path, database.today()).is_file():
        take_daily_copy(path, database.today())


def _place_marker(hidden: dict[str, list[int]]) -> None:
    """Write the marker (through a file of its own and a rename, so a reader never sees half of it)."""
    path = marker_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    scratch.write_text(json.dumps({"hidden_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "hidden": hidden},
                                  indent=1), encoding="utf-8")
    os.replace(scratch, path)
