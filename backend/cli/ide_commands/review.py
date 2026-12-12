"""`tabs ide review <file> <JSON file>` and `tabs ide review --clear [<file>]`: put a list of problems on a file in the
window, or take every problem, lens, hint and hover off a file (every file when none is named)."""
from __future__ import annotations

import json

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute

CLEAR = "--clear"
#: What a hand may weigh as the backend reads it (`MAX_BODY_BYTES` of `backend/routes/ide.py`), said here before the
#: backend has to refuse it.
MAX_BODY_BYTES = 1024 * 1024


def _parse(words: list[str]) -> dict | None:
    if words and words[0] == CLEAR and len(words) <= 2:
        return {"kind": "review-clear", "args": {"file": absolute(words[1])} if len(words) == 2 else {}}
    if len(words) != 2:
        return None
    asked = {"kind": "review", "args": {"file": absolute(words[0]), "items": _items_in(words[1])}}
    # The size the backend reads is the JSON the call sends, in which a quote or a non-ASCII letter weighs more.
    if len(json.dumps(asked).encode()) > MAX_BODY_BYTES:
        raise _too_large(words[1])
    return asked


def _too_large(path: str) -> SystemExit:
    return SystemExit(f"tabs: the problems in {path} are too many to show: the window takes at most 1 MB")


def _items_in(path: str) -> list:
    """The list of problems the JSON file holds, `[{start, end, severity, message}, ...]`. Ends the command when it holds none."""
    try:
        with open(absolute(path), "rb") as opened:
            content = opened.read(MAX_BODY_BYTES + 1)
    except OSError as refused:
        raise SystemExit(f"tabs: cannot read the problems file {path}: {refused.strerror}") from None
    if len(content) > MAX_BODY_BYTES:
        raise _too_large(path)
    try:
        items = json.loads(content.decode())
    except UnicodeDecodeError:
        raise SystemExit(f"tabs: the problems file {path} is not UTF-8 text") from None
    except ValueError:
        raise SystemExit(f"tabs: the problems file {path} is not JSON") from None
    if not isinstance(items, list):
        raise SystemExit(f"tabs: the problems file {path} must hold a JSON list of problems")
    return items


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    if asked["kind"] == "review-clear":
        return f"review cleared: {args.get('file', 'every file')}"
    return f"reviewed: {args['file']} ({len(args['items'])} problems)"


COMMAND = Command(
    word="review", usage="tabs ide review <file> <JSON file> | tabs ide review --clear [<file>]", door="actions",
    parse=_parse, show=_show)
