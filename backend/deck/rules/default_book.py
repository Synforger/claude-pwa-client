"""Which book a tab uses when it names none: the book of the boundary its tier works in. The boundary is the deepest declared
place (of a book that declares a boundary) that holds the folder the tab works in; a tab that works in none uses `personal`.
Pure: it takes the declarations and the folder. Used by the mouths that serve a tab (`doors/book_access.py`).
"""
from __future__ import annotations

from pathlib import Path

from backend.deck.book_declaration import BookDeclarations

PERSONAL_BOOK = "personal"


def default_book(declarations: BookDeclarations, working_folder: Path) -> str:
    """The name of the book a tab working in `working_folder` uses by default."""
    inside = [book for book in declarations.books
              if book.boundary is not None and (working_folder == book.place or book.place in working_folder.parents)]
    if not inside:
        return PERSONAL_BOOK
    return max(inside, key=lambda book: len(book.place.parts)).name
