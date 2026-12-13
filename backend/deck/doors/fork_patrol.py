"""What Deck does for its forks at each look of the patrol (`loops.py`): a fork whose row is gone from its book, or was done or
cancelled `FORK_KEEP_DAYS` ago (`rules/fork_keeping.py`), is closed once it is quiet; every other fork (its row is open, or closed
less than that ago) is put to sleep once it has been quiet for `FORK_QUIET_MINUTES`, to be woken by the operator's message or the
notice of the answer, so that the conversation of an answered row can still be reached. Used by `loops.py`.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from backend._common.state import sessions_meta
from backend.deck.doors import fork_door
from backend.deck.doors.open_books import database_of
from backend.deck.rules.fork_keeping import fork_is_over
from backend.deck.service import read_service
from backend.deck.store.book_declarations import read_declarations
from backend.routes.overview import is_busy
from backend.sleep.sleeper import put_to_sleep

logger = logging.getLogger(__name__)

# How long a fork that is not over must be quiet before it is put to sleep (the conversation with the operator goes on in
# turns: a fork asleep between two of them is woken by the next message, so this only spares a wake-up).
FORK_QUIET_MINUTES = 5


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def look_after_forks() -> int:
    """Close the forks that are over (`fork_is_over`) and put the other quiet ones to sleep. → how many were closed or put to sleep."""
    acted = 0
    for tab_id, meta in list(sessions_meta.items()):
        marked = fork_door.split_fork_mark(meta.deck_fork) if meta.deck_fork else None
        if marked is None or is_busy(tab_id):
            continue
        if await _row_is_over(*marked):
            await fork_door.close_fork(tab_id)
            acted += 1
        elif meta.sleep is None and await put_to_sleep(tab_id, FORK_QUIET_MINUTES):
            acted += 1
    return acted


async def _row_is_over(book: str, item_id: int) -> bool:
    """Whether the fork of the row is to be closed (`fork_is_over`); a book that cannot be read leaves it open."""
    declaration = read_declarations().find(book)
    if declaration is None or not declaration.database_file.is_file():
        return False
    database = await asyncio.to_thread(database_of, declaration)
    item = await asyncio.to_thread(read_service.get_item, database, item_id)
    events = await asyncio.to_thread(read_service.events_of, database, item_id) if item is not None else []
    return fork_is_over(item, events, _now())
