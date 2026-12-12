"""`tabs ide review <file> <JSON file>` and `tabs ide review --clear [<file>]`: put a list of problems on a file in the
window, or take every problem, lens, hint and hover off a file (every file when none is named)."""
from __future__ import annotations

import json
import sys

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute

CLEAR = "--clear"


def _parse(words: list[str]) -> dict | None:
    if words and words[0] == CLEAR and len(words) <= 2:
        return {"kind": "review-clear", "args": {"file": absolute(words[1])} if len(words) == 2 else {}}
    if len(words) != 2:
        return None
    items = _items_of(absolute(words[1]))
    if items is None:
        return None
    return {"kind": "review", "args": {"file": absolute(words[0]), "items": items}}


def _items_of(path: str) -> list | None:
    """The list of problems the JSON file holds, `[{start, end, severity, message}, ...]`; None, with the reason on stderr, when it holds none."""
    try:
        with open(path, encoding="utf-8") as opened:
            items = json.load(opened)
    except (OSError, ValueError) as unread:
        print(f"tabs: cannot read the problems from {path}: {unread}", file=sys.stderr)
        return None
    if not isinstance(items, list):
        print(f"tabs: {path} must hold a JSON list of problems [{{start, end, severity, message}}, ...]", file=sys.stderr)
        return None
    return items


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    if asked["kind"] == "review-clear":
        return f"review cleared: {args.get('file', 'every file')}"
    return f"reviewed: {args['file']} ({len(args['items'])} problems)"


COMMAND = Command(
    word="review", usage="tabs ide review <file> <JSON file> | tabs ide review --clear [<file>]", door="actions",
    parse=_parse, show=_show)
