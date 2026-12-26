"""The door of the once-a-day digest of what stands still: in every declared book this machine has a file for, the digests of the day are made and kept
(`service/stall_digest_service.py`). The sending is the patrol's, which sends what is owed (`doors/notice_sender.py`). Called by `loops.py`.
"""
from __future__ import annotations

import asyncio
import logging

from backend._common import config as _config
from backend.deck.doors.notice_relay import notice_route
from backend.deck.doors.open_books import database_of
from backend.deck.service import stall_digest_service
from backend.deck.store.book_declarations import read_declarations

logger = logging.getLogger(__name__)


def machine_of(writer: str) -> str | None:
    """The other machine the tab `writer` (as the record names it) is on, None for a tab of this machine."""
    found = notice_route.remote_tab_of(writer, _config.AGENT_MESSAGE_PEERS)
    return found[0] if found is not None else None


async def make_in_books() -> None:
    """Make the day's digests of every declared book that has a file here."""
    for declaration in read_declarations().books:
        if not declaration.database_file.is_file():
            continue
        try:
            database = await asyncio.to_thread(database_of, declaration)
            kept = await asyncio.to_thread(stall_digest_service.make_digests, database, declaration.name, machine_of=machine_of)
        except Exception:  # noqa: BLE001 (a book that cannot be looked at does not stop the others, nor the sending of what is owed)
            logger.exception("deck digest failed book=%s", declaration.name)
            continue
        if kept:
            logger.info("deck digest book=%s: %d made", declaration.name, len(kept))
