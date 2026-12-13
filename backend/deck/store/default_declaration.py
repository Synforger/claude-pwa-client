"""Putting the declaration of the `personal` book where a machine has no declaration at all, so that a fresh install can
open its first book. Writes only when the declaration folder holds no `*.txt` (and never reads one); a folder that has any
declaration is left byte for byte as it is. Called once at the start of the backend (`main.py`).
"""
from __future__ import annotations

import logging
from pathlib import Path

from backend.deck.store.book_declarations import DECLARATION_PATTERN, declaration_folder, platform_root

logger = logging.getLogger(__name__)

DEFAULT_BOOK_NAME = "personal"
DEFAULT_FILE_NAME = f"{DEFAULT_BOOK_NAME}.txt"
# The note at the head of the placed file (a `#` line is skipped by the reader).
DEFAULT_NOTE = "# backend が初めての起動で置いた。人が直してよい"
# Under `books/`, so that it never meets a file that an earlier install left directly in `state/deck/`.
DATABASE_PARTS = ("state", "deck", "books", f"{DEFAULT_BOOK_NAME}.sqlite")
PLACE_PARTS = ("state", "deck")
NO_BOUNDARY = "-"


def default_declaration_text(root: Path) -> str:
    """The declaration file of the `personal` book under the platform root `root`: the note, then one line of absolute paths."""
    database_file = root.joinpath(*DATABASE_PARTS)
    place = root.joinpath(*PLACE_PARTS)
    return f"{DEFAULT_NOTE}\n{DEFAULT_BOOK_NAME} {database_file} {place} {NO_BOUNDARY}\n"


def place_default_declaration(folder: Path | None = None, *, root: Path | None = None) -> Path | None:
    """Put `personal.txt` in `folder` (the declaration folder when not given) when it holds no `*.txt`. → the file placed, or
    `None` when a declaration is there already or the file could not be written (a warning is logged, the start goes on)."""
    where = folder if folder is not None else declaration_folder()
    platform = root if root is not None else platform_root()
    if where is None or platform is None:
        # An isolated backend (a test, a sample) and a machine with no root declare no book of their own to place.
        return None
    try:
        if where.is_dir() and any(where.glob(DECLARATION_PATTERN)):
            return None
        if any(character.isspace() for character in str(platform)):
            # A line is split on spaces, so a root with a space cannot be written as a declaration.
            logger.warning("deck: no default book declaration placed, the platform root holds a space (root=%s)", platform)
            return None
        text = default_declaration_text(platform)
        where.mkdir(parents=True, exist_ok=True)
        target = where / DEFAULT_FILE_NAME
        target.write_text(text, encoding="utf-8")
    except OSError as error:
        logger.warning("deck: the default book declaration could not be placed (folder=%s, error=%s)", where, type(error).__name__)
        return None
    logger.info("deck: placed the declaration of the book %s at %s", DEFAULT_BOOK_NAME, target)
    return target
