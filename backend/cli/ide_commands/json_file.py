"""A file a command of `tabs ide` reads for what it sends (the proposal to diff, the problems to review, a tour, the
rows of a timeline), and the size the window takes. A file that cannot be used, or a call too large, ends the command
with one line, as a command that refuses before it asks does. Imported by the files of the commands in this folder
that take such a file."""
from __future__ import annotations

import json

from backend.cli.ide_commands.forms import absolute

#: What a hand may weigh as the backend reads it (`MAX_BODY_BYTES` of `backend/routes/ide.py`, which a test holds this
#: equal to), said here before the backend has to refuse it.
MAX_BODY_BYTES = 1024 * 1024


def read_text(path: str, noun: str, too_large: str) -> str:
    """The text of the UTF-8 file `path`, which `noun` names in the lines that refuse it. Raises `SystemExit` with
    `too_large` for a file over `MAX_BODY_BYTES`, without reading more of it than that."""
    try:
        with open(absolute(path), "rb") as opened:
            content = opened.read(MAX_BODY_BYTES + 1)
    except OSError as refused:
        raise SystemExit(f"tabs: cannot read the {noun} {path}: {refused.strerror}") from None
    if len(content) > MAX_BODY_BYTES:
        raise SystemExit(too_large)
    try:
        return content.decode()
    except UnicodeDecodeError:
        raise SystemExit(f"tabs: the {noun} {path} is not UTF-8 text") from None


def read_json(path: str, noun: str, too_large: str) -> object:
    """What the JSON file `path` holds, read as `read_text` reads it; raises `SystemExit` when it is not JSON."""
    try:
        return json.loads(read_text(path, noun, too_large))
    except json.JSONDecodeError as refused:
        raise SystemExit(f"tabs: the {noun} {path} is not JSON: {refused.msg} (line {refused.lineno})") from None


def rows_in(path: str) -> list[dict]:
    """The rows of the JSON file `path`: a list of objects. Raises `SystemExit` with a line for the file that cannot be
    read, is over 1 MB, is not UTF-8, is not JSON, or is not a list of objects."""
    rows = read_json(path, "file", f"tabs: the file {path} is too large: the window takes at most 1 MB")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise SystemExit(f"tabs: the file {path} must hold a JSON list of objects")
    return rows


def refuse_over_size(asked: dict, too_large: str) -> None:
    """Raises `SystemExit` with `too_large` when the JSON of `asked` weighs more than the backend takes: a quote or a
    non-ASCII letter weighs more in it than in the file it came from."""
    if len(json.dumps(asked).encode()) > MAX_BODY_BYTES:
        raise SystemExit(too_large)
