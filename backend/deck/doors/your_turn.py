"""The picture of "your turn" for the operator: the subtasks that wait for the operator in every book, each with its way from the goal
and in the one order of what to do (`rules/priority_order.py`, put together over the books by `order_key`); the answered ones of the last week, which stay with their answer; and the rows that
are provisional, for the operator to confirm (each with the tab that made it, `made_by`). The count on the band also holds the sittings of the changes a tab
made on its own that the operator has not seen (`changed_count`, `rules/review_lines.py`). Reads only. Used by `routes/deck_operator.py` and by the `deck` channel (the count on the band).
"""
from __future__ import annotations

from typing import Any, Sequence

from backend.deck.doors.book_reader import path_of
from backend.deck.doors.row_view import row_json
from backend.deck.rules.answered_window import is_shown
from backend.deck.rules.dates import parse_time
from backend.deck.rules.priority_order import order_heads, priority_order
from backend.deck.rules.review_lines import sitting_count
from backend.deck.service import read_service, review_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, EventKind, Level, State, WriterKind

FAR_DAY = "9999-12-31"
# A row with no place in its book's order (put away for someday) goes after every row that has one: it is judged as blocked
# and as no deadline near, and its place is past any rank.
NO_PLACE_HEAD = (1, 1)
NO_PLACE_RANK = 2**31 - 1


def order_key(head: tuple[int, int], rank: int | None, item: dict[str, Any]) -> list[Any]:
    """The key that puts the open rows of every book in the one order of what to do, to be compared part by part:
    `[blocked (0/1), no deadline within 3 days (0/1), rank in its own book, due day (`FAR_DAY` when none), book, id]`.
    The first two parts are `rules/priority_order.py`'s, so a blocked row of one book is below an unblocked row of another."""
    return [*head, NO_PLACE_RANK if rank is None else rank, item["due"] or FAR_DAY, item["book"], item["id"]]


def _made_by(database: DeckDatabase, item_id: int) -> str | None:
    """The tab that made the row (the writer of the first line of its record when it is a tab), or None."""
    for event in read_service.events_of(database, item_id):
        if event.kind is EventKind.CREATED:
            return event.writer_id if event.writer_kind is WriterKind.TAB else None
    return None


def _events_by_row(database: DeckDatabase) -> dict[int, list]:
    """The record of every row of the book, by the row's id, each oldest first."""
    found: dict[int, list] = {}
    for event in read_service.events_of(database):
        found.setdefault(event.item_id, []).append(event)
    return found


def read_your_turn(books: Sequence[tuple[str, DeckDatabase]]) -> dict[str, Any]:
    """`{open, answered, provisional, count}` over the books. `open` is in the one order of what to do, each row with its
    `order_key` (the screen puts the rows of books it read at different times together by the same key). `answered` is the rows answered
    within the last `ANSWERED_KEEP_DAYS` days (`rules/answered_window.py`), newest first."""
    open_rows: list[dict[str, Any]] = []
    answered: list[dict[str, Any]] = []
    provisional: list[dict[str, Any]] = []
    changed_count = 0
    for name, database in books:
        changed_count += sitting_count(review_service.unseen_changes(database))
        items = read_service.list_items(database)
        by_id = {item.id: item for item in items}
        labels = read_service.labels_by_item(database)
        links = read_service.list_links(database)
        today = database.today()
        ranks = {item.id: place for place, item in enumerate(priority_order(items, links, today))}
        heads = order_heads(items, links, today)
        now = parse_time(database.now())
        records = _events_by_row(database) if now is not None and any(item.state is State.DONE for item in items) else {}
        for item in items:
            asked = {"item": row_json(name, item, labels.get(item.id or 0, ()), rank=ranks.get(item.id)), "path": path_of(item, by_id)}
            if item.state is State.PROVISIONAL:
                provisional.append({**asked, "made_by": _made_by(database, item.id or 0)})
            elif item.assignee == OPERATOR and item.level is Level.SUBTASK:
                if item.state is State.DONE:
                    if now is None or is_shown(item, records.get(item.id or 0, ()), now):
                        answered.append(asked)
                elif item.state not in CLOSED_STATES:
                    asked["order_key"] = order_key(heads.get(item.id, NO_PLACE_HEAD), ranks.get(item.id), asked["item"])
                    open_rows.append(asked)
    open_rows.sort(key=lambda row: row["order_key"])
    answered.sort(key=lambda row: row["item"]["updated_at"], reverse=True)
    return {"ok": True, "open": open_rows, "answered": answered, "provisional": provisional, "changed_count": changed_count,
            "count": len(open_rows) + changed_count}
