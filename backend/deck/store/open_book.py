"""Opening a book by its name: the declaration files say which file it is, the folder of that file and the folder of its day's
copies (`backups/`) are made, parents and all, when they are not there (a tab cannot make a folder of a boundary the
guard closes to it), and the tables are brought up to date. Which book a tab uses by default is the mouth's choice. Used by
those mouths.
"""
from __future__ import annotations

from pathlib import Path

from backend.deck.book_declaration import BookDeclaration
from backend.deck.rules.book_declarations import resolve_book
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.daily_backup import BACKUP_FOLDER
from backend.deck.store.deck_database import Clock, DeckDatabase, utc_now
from backend.deck.store.scale import ScaleSourceReader


def open_book(book: str, *, folder: Path | None = None, clock: Clock = utc_now, scale_source: ScaleSourceReader | None = None) -> DeckDatabase:
    """Open the book `book` as the declaration files in `folder` (the declaration folder when not given) say. Raises
    `Refused(["unknown_book"])` for a name no file declares."""
    return open_declared(resolve_book(read_declarations(folder), book), clock=clock, scale_source=scale_source)


def open_declared(declaration: BookDeclaration, *, clock: Clock = utc_now, scale_source: ScaleSourceReader | None = None) -> DeckDatabase:
    """Open the book a declaration names, making the folders of its file and of its day's copies when they are not there."""
    (declaration.database_file.parent / BACKUP_FOLDER).mkdir(parents=True, exist_ok=True)
    database = DeckDatabase.open(declaration.database_file, clock=clock, scale_source=scale_source)
    database.use_company(declaration.boundary is not None)
    database.use_book_name(declaration.name)
    return database
