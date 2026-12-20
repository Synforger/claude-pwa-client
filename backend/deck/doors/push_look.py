"""One look of the push to the operator's device: read what is "your turn" in each book (`doors/your_turn.py`, only called) and the rows
the operator asked for that are done, keep what is new (not marked in `push_marks`), send it as one message, and mark it. The first
look of a book marks what is in it without sending (`BASELINE_KEY`), so that a book with old rows does not push them all at once.
When the push is switched off the lines are marked and not sent, so that switching it on does not send what came meanwhile. What
sends is given in (`push_sender.py` in the backend, a list in a test). Used by `push_loop.py`.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, Sequence

from backend.deck.doors.open_books import database_of
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.rules.push_lines import BASELINE_KEY, PushLine, done_lines, new_lines, turn_lines
from backend.deck.rules.push_message import PushMessage, push_message
from backend.deck.rules.review_lines import sitting_heads
from backend.deck.service import push_mark_service, read_service, review_service
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase

logger = logging.getLogger(__name__)

# What sends one message to the operator's device.
Send = Callable[[PushMessage], Awaitable[None]]
OpenBook = tuple[str, DeckDatabase]


def declared_open_books() -> list[OpenBook]:
    """Each declared book whose file is there, with its open file (read again at each look, so a book declared later is looked at too)."""
    return [(declaration.name, database_of(declaration)) for declaration in read_declarations().books if declaration.database_file.is_file()]


def book_lines(book: str, database: DeckDatabase) -> list[PushLine]:
    """Everything the book has now that may be told: what is "your turn", then the done rows the operator asked for."""
    items = read_service.list_items(database)
    by_id = {item.id: item for item in items}
    heads = sitting_heads(review_service.unseen_changes(database))
    sittings = {sitting: (by_id[head.item_id].title if head.item_id in by_id else "") for sitting, head in heads.items()}
    return [*turn_lines(book, read_your_turn([(book, database)]), sittings), *done_lines(book, items)]


def unsent_lines(book: str, database: DeckDatabase) -> list[PushLine]:
    """The lines of the book not told yet. The first look of a book marks all it holds and gives none."""
    lines = book_lines(book, database)
    marked = push_mark_service.marked_keys(database)
    if BASELINE_KEY not in marked:
        push_mark_service.keep_marks(database, [*(line.key for line in lines), BASELINE_KEY])
        return []
    return new_lines(lines, marked)


async def look_for_pushes(books: Sequence[OpenBook], send: Send, *, enabled: bool) -> int:
    """Look in each book, send what is new in all of them as one message, and mark it (a send that failed leaves it unmarked, so the
    next look tries again). → how many lines were told (0 when the push is off)."""
    waiting: list[tuple[DeckDatabase, list[PushLine]]] = []
    for book, database in books:
        if lines := await asyncio.to_thread(unsent_lines, book, database):
            waiting.append((database, lines))
    told = [line for _, lines in waiting for line in lines]
    if (message := push_message(told)) is None:
        return 0
    if enabled:
        await send(message)
        logger.info("deck push sent: %s", message.body)
    for database, lines in waiting:
        await asyncio.to_thread(push_mark_service.keep_marks, database, [line.key for line in lines])
    return len(told) if enabled else 0
