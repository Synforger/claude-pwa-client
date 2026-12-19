"""The books the backend has open: each declared book's file is opened once and kept, since a connection is made to be used by
many calls (`DeckDatabase` holds its own lock). Opened when first asked for; closed at the backend's stop. Used by every
mouth that reads or writes a book.
"""
from __future__ import annotations

import threading
from pathlib import Path

from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors.yardstick import Yardstick
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.open_book import open_declared

_lock = threading.Lock()
_opened: dict[Path, DeckDatabase] = {}


def database_of(declaration: BookDeclaration) -> DeckDatabase:
    """The open file of the book (opened, and its folders made, on the first call)."""
    with _lock:
        found = _opened.get(declaration.database_file)
        if found is None:
            found = _opened[declaration.database_file] = open_declared(declaration, scale_source=Yardstick.read)
        return found


def close_all() -> None:
    """Close every file that is open (at the backend's stop, and between tests)."""
    with _lock:
        for database in _opened.values():
            database.close()
        _opened.clear()
