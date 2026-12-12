"""A notebook as the declaration files name it: the name, the file of its database, the folder it stands for (the place the
guard is asked about when a write names the book) and the boundary a tab must be able to read to read it (`None` for no
boundary). `BookDeclarations` is what a read of all the declaration files gives: the books that are sound, and one line
for each line that is not. Used by `rules/book_declarations.py` and `store/book_declarations.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class BookDeclaration:
    name: str
    database_file: Path
    place: Path
    boundary: str | None


@dataclass(frozen=True, slots=True)
class BookDeclarations:
    books: tuple[BookDeclaration, ...] = ()
    problems: tuple[str, ...] = ()

    def find(self, name: str) -> BookDeclaration | None:
        return next((book for book in self.books if book.name == name), None)
