"""The picture the `deck` channel of the unified stream carries: for each declared book the number its writes moved
(`doors/deck_wake.py`), and how many rows wait for the operator in all of them. No title, text or name is in it: a screen reads
those through the operator's doors when a number changed. Reads only. Used by `routes/unified_stream.py`.
"""
from __future__ import annotations

import asyncio
from typing import Any

from backend.deck.doors import deck_wake
from backend.deck.doors.open_books import database_of
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.store.book_declarations import read_declarations


async def snapshot() -> dict[str, Any]:
    """`{revisions, your_turn}`: one revision for each declared book (0 for a book not written since the backend started)."""
    return await asyncio.to_thread(_snapshot)


def _snapshot() -> dict[str, Any]:
    declared = read_declarations().books
    moved = deck_wake.revisions()
    opened = [(book.name, database_of(book)) for book in declared if book.database_file.is_file()]
    return {"revisions": {book.name: moved.get(book.name, 0) for book in declared},
            "your_turn": read_your_turn(opened)["count"]}
