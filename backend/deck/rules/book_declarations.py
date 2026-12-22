"""Reading the lines of the declaration files of the books. One line is `<book name> <database file> <place folder> <readable
boundary>`, separated by spaces; a `#` line and an empty line are skipped, `~` opens to the home folder, and `-` as the
boundary means none. A database field `peer:<machine>` declares a book kept on that machine (`RemoteBook`): it has no file here, and its boundary
must be `-`. Pure: it takes the text of each file (with the name of the file, for the report) and the home folder,
and gives back the sound books and a line for each fault (`<file>:<line>: <code>`), so one bad line stops no other book.
Used by `store/book_declarations.py`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

from backend.deck.book_declaration import BookDeclaration, BookDeclarations, RemoteBook
from backend.deck.refused import Refused

FIELD_COUNT = 4
NO_BOUNDARY = "-"
PEER_PREFIX = "peer:"


def parse_declarations(files: Sequence[tuple[str, str]], home: Path) -> BookDeclarations:
    """The books of the declaration files `files` (pairs of a file's name and its text), in the order given. The first
    declaration of a name stands; a later one with the same name is reported."""
    books: list[BookDeclaration] = []
    remote: list[RemoteBook] = []
    problems: list[str] = []
    for file_name, text in files:
        for number, line in enumerate(text.splitlines(), start=1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            book, fault = _parse_line(line, home)
            if fault is None and any(known.name == book.name for known in (*books, *remote)):
                fault = f"duplicate_book:{book.name}"
            if fault is not None:
                problems.append(f"{file_name}:{number}: {fault}")
            elif isinstance(book, RemoteBook):
                remote.append(book)
            else:
                books.append(book)
    return BookDeclarations(tuple(books), tuple(problems), tuple(remote))


def resolve_book(declarations: BookDeclarations, name: str) -> BookDeclaration:
    """The declaration of the book `name`. Raises `Refused(["unknown_book"])` for a name no file declares."""
    found = declarations.find(name)
    if found is None:
        raise Refused(["unknown_book"])
    return found


def _parse_line(line: str, home: Path) -> tuple[BookDeclaration | RemoteBook | None, str | None]:
    fields = line.split()
    if len(fields) != FIELD_COUNT:
        return None, f"bad_line:needs_{FIELD_COUNT}_fields"
    name, database_file, place, boundary = fields
    if "/" in name or "," in name or name.startswith("."):
        return None, f"invalid_book_name:{name}"
    if database_file.startswith(PEER_PREFIX):
        return _parse_remote(name, database_file.removeprefix(PEER_PREFIX), place, boundary, home)
    paths = [_open_home(field, home) for field in (database_file, place)]
    if any(not path.is_absolute() for path in paths):
        return None, f"path_not_absolute:{name}"
    return BookDeclaration(name, paths[0], paths[1], None if boundary == NO_BOUNDARY else boundary), None


def _parse_remote(name: str, machine: str, place: str, boundary: str, home: Path) -> tuple[RemoteBook | None, str | None]:
    if not machine or "/" in machine:
        return None, f"invalid_peer_machine:{name}"
    if boundary != NO_BOUNDARY:
        return None, f"peer_book_has_boundary:{name}"
    folder = _open_home(place, home)
    if not folder.is_absolute():
        return None, f"path_not_absolute:{name}"
    return RemoteBook(name, machine, folder), None


def _open_home(text: str, home: Path) -> Path:
    if text == "~":
        return home
    return home / text[2:] if text.startswith("~/") else Path(text)
