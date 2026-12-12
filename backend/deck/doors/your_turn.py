"""The picture of "your turn" for the operator: the subtasks that wait for the operator in every book, each with its way from the goal
and in the one order of what to do (`rules/priority_order.py`); the answered ones, which stay with their answer; and the rows that
are provisional, for the operator to confirm. Reads only. Used by `routes/deck_operator.py` and by the `deck` channel (the count on the band).
"""
from __future__ import annotations

from typing import Any, Sequence

from backend.deck.doors.book_reader import path_of
from backend.deck.doors.row_view import row_json
from backend.deck.service import read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, Level, State

# How many answered rows the screen is given: the newest ones, as the screen shows a column of them.
ANSWERED_SHOWN = 50
FAR_DAY = "9999-12-31"


def _place(row: dict[str, Any]) -> tuple:
    """Where an open row goes: the rows with a place in their book's order first, by that place; then the nearer due day, the book."""
    item = row["item"]
    rank = item["rank"]
    return (rank is None, rank or 0, item["due"] or FAR_DAY, item["book"], item["id"])


def read_your_turn(books: Sequence[tuple[str, DeckDatabase]]) -> dict[str, Any]:
    """`{open, answered, provisional, count}` over the books. `open` is in the one order of what to do: each book keeps its own
    order (the `rank` of its rows), and the books are put together by it, a tie by the nearer due day, then by the book (as the
    screen of today puts them together). `answered` is newest first."""
    open_rows: list[dict[str, Any]] = []
    answered: list[dict[str, Any]] = []
    provisional: list[dict[str, Any]] = []
    for name, database in books:
        items = read_service.list_items(database)
        by_id = {item.id: item for item in items}
        labels = read_service.labels_by_item(database)
        ranks = {item.id: place for place, item in enumerate(read_service.ordered_items(database))}
        for item in items:
            asked = {"item": row_json(name, item, labels.get(item.id or 0, ()), rank=ranks.get(item.id)), "path": path_of(item, by_id)}
            if item.state is State.PROVISIONAL:
                provisional.append(asked)
            elif item.assignee == OPERATOR and item.level is Level.SUBTASK:
                if item.state is State.DONE:
                    answered.append(asked)
                elif item.state not in CLOSED_STATES:
                    open_rows.append(asked)
    open_rows.sort(key=_place)
    answered.sort(key=lambda row: row["item"]["updated_at"], reverse=True)
    return {"ok": True, "open": open_rows, "answered": answered[:ANSWERED_SHOWN], "provisional": provisional,
            "count": len(open_rows)}
