"""`tabs ide review <file> <JSON file>` and `tabs ide review --clear [<file>]`: put a list of problems on a file in the
window, or take every problem, lens, hint and hover off a file (every file when none is named)."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute
from backend.cli.ide_commands.json_file import read_json, refuse_over_size

CLEAR = "--clear"


def _parse(words: list[str]) -> dict | None:
    if words and words[0] == CLEAR and len(words) <= 2:
        return {"kind": "review-clear", "args": {"file": absolute(words[1])} if len(words) == 2 else {}}
    if len(words) != 2:
        return None
    asked = {"kind": "review", "args": {"file": absolute(words[0]), "items": _items_in(words[1])}}
    refuse_over_size(asked, _too_large(words[1]))
    return asked


def _too_large(path: str) -> str:
    return f"tabs: the problems in {path} are too many to show: the window takes at most 1 MB"


def _items_in(path: str) -> list:
    """The list of problems the JSON file holds, `[{start, end, severity, message}, ...]`. Ends the command when it holds none."""
    items = read_json(path, "problems file", _too_large(path))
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
