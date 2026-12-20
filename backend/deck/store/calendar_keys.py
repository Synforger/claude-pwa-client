"""The key file of the calendars of each book, from the client's configuration: `deck_calendars` is an object with a row for
each book, `{"<book>": {"credentials_file": "<path>"}}`, a row the same as the `default` of `calendar` (Google's OAuth form,
scope `calendar.readonly`). A book with no row has no calendar to read. A row that cannot be used is left out. Used by
`calendar_loop.py` and `calendar_door.py`.
"""
from __future__ import annotations

from pathlib import Path

from backend._common import config as _config

CONFIG_KEY = "deck_calendars"
KEY_FIELD = "credentials_file"


def key_files() -> dict[str, Path]:
    """The key file of each book that has one, by the book's name."""
    raw = _config.get_config().get(CONFIG_KEY)
    if not isinstance(raw, dict):
        return {}
    return {book: Path(row[KEY_FIELD]).expanduser() for book, row in raw.items()
            if isinstance(row, dict) and isinstance(row.get(KEY_FIELD), str) and row[KEY_FIELD]}


def key_file_of(book: str) -> Path | None:
    """The key file of the calendars of `book`; None when it has none."""
    return key_files().get(book)
