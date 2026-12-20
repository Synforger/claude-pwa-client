"""One book as the list reads it: its name, whether it is the company's or a personal one (`kind`, by its declaration), its rows, the lines between them, the health Deck advises, the late tasks under a goal or a project
and the child tabs working on a subtask. Reads only. Used by `routes/deck_operator.py` (the list of the screen) and by
`peer_given.py` (the same picture, for the other machine's screen).
"""
from __future__ import annotations

from typing import Any

from backend._common.state import sessions_meta
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import book_reader
from backend.deck.doors.row_view import link_json
from backend.deck.service import read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.routes.overview import is_busy


def _is_working_child(session_id: str) -> bool:
    """Whether the conversation is a child tab (one a tab opened to hand work to) whose claude is working now."""
    tab = sessions_meta.get(session_id)
    return tab is not None and tab.child and is_busy(session_id)


def book_picture(book: BookDeclaration, database: DeckDatabase) -> dict[str, Any]:
    rows = book_reader.read_rows(database, book.name)
    return {"name": book.name, "kind": book.kind, "items": rows,
            "links": [link_json(link) for link in read_service.list_links(database)],
            "health_advice": {str(item_id): health.value for item_id, health in read_service.health_advice(database).items()},
            "obstacles": {str(item_id): titles for item_id, titles in read_service.late_task_titles(database).items()},
            "working_children": {str(item_id): count for item_id, count
                                 in read_service.working_children_of_subtasks(database, _is_working_child).items()}}
