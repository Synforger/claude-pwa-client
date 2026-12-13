"""The changes the operator is told of: each line of the record that a tab wrote on its own and the operator has not seen, with the row
it changed, newest first. Reads only. Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

from typing import Any, Sequence

from backend.deck.doors.row_view import row_json
from backend.deck.doors.tab_alive import tab_is_alive
from backend.deck.service import read_service, review_service
from backend.deck.store.deck_database import DeckDatabase


def read_changes(books: Sequence[tuple[str, DeckDatabase]]) -> list[dict[str, Any]]:
    """`{book, event_id, item_id, at, writer_id, writer_alive, kind, payload, item}` for each line not yet seen, over the books, newest first."""
    found: list[dict[str, Any]] = []
    for name, database in books:
        lines = review_service.unseen_changes(database)
        if not lines:
            continue
        items = {item.id: item for item in read_service.list_items(database)}
        labels = read_service.labels_by_item(database)
        found += [{"book": name, "event_id": line.id, "item_id": line.item_id, "at": line.at, "writer_id": line.writer_id, "writer_alive": tab_is_alive(line.writer_id),
                   "kind": line.kind.value, "payload": line.payload, "item": row_json(name, items[line.item_id], labels.get(line.item_id, ()))}
                  for line in lines if line.item_id in items]
    found.sort(key=lambda change: (change["at"], change["event_id"]), reverse=True)
    return found
