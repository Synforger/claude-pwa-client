"""A notebook as the declaration files name it: the name, the file of its database, the folder it stands for (the place the
guard is asked about when a write names the book) and the boundary a tab must be able to read to read it (`None` for no
boundary). `BookDeclarations` is what a read of all the declaration files gives: the books that are sound, and one line
for each line that is not. A book kept on the other machine (`RemoteBook`, the line `<name> peer:<machine> <place> -`) is not one of `books`: every mouth
that opens a book's file reads `books` and so never meets one, and only the mouths that carry a read or a write to the other machine read `remote`.
Used by `rules/book_declarations.py` and `store/book_declarations.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

#: What a book is by its declaration: a book that declares a boundary is the company's, a book with none is the operator's own (personal). The screen
#: splits every view by this (`/deck/operator/items` and `/deck/operator/your-turn` carry it), and the doors that give a book to another machine
#: give the personal ones only.
COMPANY = "company"
PERSONAL = "personal"


@dataclass(frozen=True, slots=True)
class BookDeclaration:
    name: str
    database_file: Path
    place: Path
    boundary: str | None

    @property
    def kind(self) -> str:
        """`COMPANY` for a book inside a boundary, `PERSONAL` for one with no boundary."""
        return PERSONAL if self.boundary is None else COMPANY


@dataclass(frozen=True, slots=True)
class RemoteBook:
    """A book this machine does not keep: its file is on the machine `machine` (a key of `agent_message_peers`), whose backend this one carries every
    read and write of it to. `place` is the folder on this machine the guard judges the words of a write by, as for a book kept here; such a book has
    no boundary (a book inside a boundary never leaves its machine)."""
    name: str
    machine: str
    place: Path

    @property
    def kind(self) -> str:
        return PERSONAL


@dataclass(frozen=True, slots=True)
class BookDeclarations:
    books: tuple[BookDeclaration, ...] = ()
    problems: tuple[str, ...] = ()
    remote: tuple[RemoteBook, ...] = ()

    def find(self, name: str) -> BookDeclaration | None:
        return next((book for book in self.books if book.name == name), None)

    def find_remote(self, name: str) -> RemoteBook | None:
        return next((book for book in self.remote if book.name == name), None)
