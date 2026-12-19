"""The key file of the CalDAV calendar of each book: `deck-caldav-<book>.json` in the client's folder of keys. A book with no file
there has no CalDAV calendar to write to. Used by `caldav_loop.py`.
"""
from __future__ import annotations

from pathlib import Path

from backend._common import paths

KEY_FILE_NAME = "deck-caldav-{book}.json"


def key_file_of(book: str) -> Path | None:
    """The key file of `book`; None when the book has none (or its name could not be a part of a file's name)."""
    if not book or "/" in book or book.startswith("."):
        return None
    path = paths.SECRETS_DIR / KEY_FILE_NAME.format(book=book)
    return path if path.is_file() else None
