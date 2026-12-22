"""Which of the books a read names are kept on the other machine. Pure. Used by `routes/deck.py` and `routes/deck_operator.py` (the doors that read several books).
"""
from __future__ import annotations

from backend.deck.book_declaration import BookDeclarations, RemoteBook

BOOK_SEPARATOR = ","


def names_of(text: str | None) -> list[str] | None:
    """The names of `a,b`, once each in the order written; None for a read that names none."""
    if not text:
        return None
    return list(dict.fromkeys(part.strip() for part in text.split(BOOK_SEPARATOR) if part.strip()))


def remote_named(declared: BookDeclarations, names: list[str] | None) -> list[RemoteBook]:
    """The books of `names` that the other machine keeps; every one of them for no name."""
    if names is None:
        return list(declared.remote)
    return [found for name in names if (found := declared.find_remote(name)) is not None]


def local_names(declared: BookDeclarations, names: list[str]) -> list[str]:
    """The names of `names` that are not kept on the other machine."""
    return [name for name in names if declared.find_remote(name) is None]
