"""`tabs ide hint <file>:<line>:<column> <text>`: put a text inside that line at that column in the window, in place of the one it had."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import place_of


def _parse(words: list[str]) -> dict | None:
    place = place_of(words[0]) if len(words) == 2 else None
    if place is None or place[2] is None:
        return None
    file, line, column = place
    return {"kind": "hint", "args": {"file": file, "line": line, "column": column, "text": words[1]}}


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    return f"hint: {args['file']}:{args['line']}:{args['column']}"


COMMAND = Command(
    word="hint", usage="tabs ide hint <file>:<line>:<column> <text>", door="actions", parse=_parse, show=_show)
