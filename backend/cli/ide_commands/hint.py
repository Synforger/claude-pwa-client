"""`tabs ide hint <file>:<line>:<column> <text>`: put a text inside that line at that column in the window, in place of the one it had."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute, line_of


def _parse(words: list[str]) -> dict | None:
    if len(words) != 2:
        return None
    rest, _, column_text = words[0].rpartition(":")
    file, _, line_text = rest.rpartition(":")
    line, column = line_of(line_text), line_of(column_text)
    if not file or line is None or column is None:
        return None
    return {"kind": "hint", "args": {"file": absolute(file), "line": line, "column": column, "text": words[1]}}


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    return f"hint: {args['file']}:{args['line']}:{args['column']}"


COMMAND = Command(
    word="hint", usage="tabs ide hint <file>:<line>:<column> <text>", door="actions", parse=_parse, show=_show)
