"""A JSON file a command of `tabs ide` takes for its rows (the files to review, the rows of a timeline). A file that
cannot be used ends the command with one line, as a command that refuses before it asks does. Imported by the files of
the commands in this folder that take such a file."""
from __future__ import annotations

import json

from backend.cli.ide_commands.forms import absolute

#: What a hand may weigh as the backend reads it (`MAX_BODY_BYTES` of `backend/routes/ide.py`), said here before the
#: backend has to refuse it.
MAX_FILE_BYTES = 1024 * 1024


def rows_in(path: str) -> list[dict]:
    """The rows of the JSON file `path`: a list of objects. Raises `SystemExit` with a line for the file that cannot be
    read, is over 1 MB, is not UTF-8, is not JSON, or is not a list of objects."""
    try:
        with open(absolute(path), "rb") as opened:
            content = opened.read(MAX_FILE_BYTES + 1)
    except OSError as refused:
        raise SystemExit(f"tabs: cannot read the file {path}: {refused.strerror}") from None
    if len(content) > MAX_FILE_BYTES:
        raise SystemExit(f"tabs: the file {path} is too large: the window takes at most 1 MB")
    try:
        rows = json.loads(content.decode())
    except UnicodeDecodeError:
        raise SystemExit(f"tabs: the file {path} is not UTF-8 text") from None
    except json.JSONDecodeError as refused:
        raise SystemExit(f"tabs: the file {path} is not JSON: {refused.msg} (line {refused.lineno})") from None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise SystemExit(f"tabs: the file {path} must hold a JSON list of objects")
    return rows
