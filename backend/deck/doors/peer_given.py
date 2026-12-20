"""What this machine gives the other machine's screen of its Deck: the pictures of "your turn" and of the list, read from the books that
have no boundary and from no other (`boundary is None` in the declaration). A book inside a boundary is not opened here at all, so
no row of it can be in an answer, whatever a read of the other books holds. Only the open and the answered rows of "your turn" and the proposals leave:
the proposals are given to be read (the other machine's screen shows no door that decides them: they are decided on this machine, where the tab that put them forward is) and the
changes are not given at all (a change is put back through a door that writes, which only this machine has).
Reads only. Used by `routes/deck_peer.py`; the calling end is `peer_books.py`.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors.book_picture import book_picture
from backend.deck.doors.open_books import database_of
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase


def given_books() -> list[tuple[BookDeclaration, DeckDatabase]]:
    """The declared books that may leave this machine (= no boundary), opened; a book whose file is not there yet has nothing to give."""
    return [(book, database_of(book)) for book in read_declarations().books if book.boundary is None and book.database_file.is_file()]


def your_turn() -> dict[str, Any]:
    """`{open, answered, proposals}` of the books given: the rows that wait for the operator, the answered ones and the proposals that wait for a decision, as `read_your_turn` reads them."""
    turn = read_your_turn([(book.name, database) for book, database in given_books()])
    return {"open": turn["open"], "answered": turn["answered"], "proposals": turn["proposals"]}


def items() -> dict[str, Any]:
    """`{today, books}`: the picture of each book given, as the list of the screen reads it."""
    return {"today": date.today().isoformat(), "books": [book_picture(book, database) for book, database in given_books()]}
