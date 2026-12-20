"""Which books a tab may read, and which one it uses when it names none. A book that declares a boundary is read only by a tab
the guard says may read the place of the book; the book of the tab's own boundary needs no answer (the folder the tab works in
counts as read), and a book with no boundary is read by every tab. A name that is declared but not readable is
answered as one that is not declared (`deck_unknown_book`), so that the answer tells nothing of the boundary. Used by
`routes/deck.py`.
"""
from __future__ import annotations

import asyncio

from backend._common.errors import raise_error
from backend.deck.book_declaration import BookDeclaration, BookDeclarations
from backend.deck.doors.caller import Caller
from backend.deck.doors.guard_commands import covers_command
from backend.deck.rules.default_book import default_book
from backend.deck.store.book_declarations import read_declarations
from backend.tickets import guard_command
from backend.tickets.ticket_checks import session_of

BOOK_SEPARATOR = ","


async def readable_books(caller: Caller, declarations: BookDeclarations | None = None) -> list[BookDeclaration]:
    """The declared books the caller may read, in the order they are declared."""
    declared = declarations if declarations is not None else read_declarations()
    own = default_book(declared, caller.working_folder)
    answers = await asyncio.gather(*(_may_read(caller, book, own) for book in declared.books))
    return [book for book, may in zip(declared.books, answers) if may]


async def chosen_books(caller: Caller, names: str | None) -> list[BookDeclaration]:
    """The books a read or a write names (`a,b`; the tab's default book when left out), each of them readable.
    `deck_unknown_book` (404) for one that is not."""
    declared = read_declarations()
    wanted = [name.strip() for name in names.split(BOOK_SEPARATOR) if name.strip()] if names else [
        default_book(declared, caller.working_folder)]
    readable = {book.name: book for book in await readable_books(caller, declared)}
    chosen: list[BookDeclaration] = []
    for name in dict.fromkeys(wanted):
        if name not in readable:
            raise_error(404, "deck_unknown_book", f"その帳面はありません: {name}", book=name)
        chosen.append(readable[name])
    return chosen


def default_book_name(caller: Caller) -> str:
    """The name of the book the caller uses when it names none."""
    return default_book(read_declarations(), caller.working_folder)


async def _may_read(caller: Caller, book: BookDeclaration, own: str) -> bool:
    if book.boundary is None or book.name == own:
        return True
    command = covers_command()
    if command is None:
        return True
    names = {"session": session_of(caller.tab_id), "place": str(book.place), "folder": str(caller.working_folder)}
    return (await guard_command.run_command(command, names)).status == 0
