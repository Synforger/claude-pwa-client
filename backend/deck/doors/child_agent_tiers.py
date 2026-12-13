"""Brings the old tier ids of the books to the id of the agent they belong to, when the backend starts. A tab that is a child tab once wrote
the id of its tier with the id of the child agent (`agent_sub:tiers/X`), which this machine does not start tabs for (`tier_agents`), so the
conversation of a row or a proposal that names it found no tab. The ids that begin with a child agent of the configuration (`child_agent`
of an agent) are written with that agent's id (`agent_a:tiers/X`) in the owner and the assignee of the rows and the tier of the proposals
(`store/child_agent_tier_rows.py`). Written the way `stray_standing.py` hides the strays, with no marker: a book with nothing to write is not
touched, so a second run writes nothing. Before a book is written, the day's copy of its file is made when the day has none. A failure is logged
by its kind and the backend goes on. The log holds a book's name and a count, never a row. Called by `main.py` (`rewrite_on_start`).
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from pathlib import Path

from backend._common import config as _config
from backend._common.agent_roles import parent_agent_ids
from backend.deck.doors import deck_wake
from backend.deck.doors.open_books import database_of
from backend.deck.doors.tier_id import SEPARATOR
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.child_agent_tier_rows import count_rows, rewrite_rows
from backend.deck.store.daily_backup import copy_path, take_daily_copy
from backend.deck.store.deck_database import DeckDatabase

logger = logging.getLogger(__name__)


async def rewrite_on_start(after: asyncio.Task | None = None) -> None:
    """The rewriting as the backend's start runs it, beside the other work. `after` is the new words of the standing rows (which itself waits for
    the hiding of the strays): both write to the same books and take the same day's copy, so they finish first."""
    if after is not None:
        await asyncio.wait({after})
    try:
        await asyncio.to_thread(rewrite_tiers)
    except Exception as error:
        logger.error("deck child agent tiers: not rewritten (%s)", type(error).__name__)


def rewrite_tiers(parents: Mapping[str, str] | None = None) -> dict[str, int]:
    """Write the id of the parent agent in place of the id of each child agent in every declared book. `parents` is each child agent's parent
    (the configuration's when not given). → how many ids were written, by the name of each book that had any."""
    agents = _config.get_config().get("agents")
    pairs = parents if parents is not None else parent_agent_ids(agents if isinstance(agents, dict) else {})
    written: dict[str, int] = {}
    for book in read_declarations().books:
        if not pairs or not book.database_file.is_file():
            continue
        database = database_of(book)
        prefixes = [(f"{child}{SEPARATOR}", f"{parent}{SEPARATOR}") for child, parent in pairs.items()]
        if not any(count_rows(database, child_prefix) for child_prefix, _ in prefixes):
            continue
        _copy_first(database)
        count = sum(rewrite_rows(database, child_prefix, parent_prefix) for child_prefix, parent_prefix in prefixes)
        written[book.name] = count
        deck_wake.changed(book.name)
        logger.warning("deck child agent tiers rewritten: book=%s count=%d", book.name, count)
    return written


def _copy_first(database: DeckDatabase) -> None:
    """Make the day's copy of the file when the day has none (a copy made earlier today already holds the ids as they were)."""
    path = Path(database.path)
    if not copy_path(path, database.today()).is_file():
        take_daily_copy(path, database.today())
