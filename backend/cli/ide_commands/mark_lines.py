"""`tabs ide mark <file> <start>-<end> [--color info|warn|ok]`: colour those lines in the window."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute, lines_of

COLORS = ("info", "warn", "ok")


def _parse(words: list[str]) -> dict | None:
    if len(words) == 2:
        color = COLORS[0]
    elif len(words) == 4 and words[2] == "--color" and words[3] in COLORS:
        color = words[3]
    else:
        return None
    lines = lines_of(words[1])
    if lines is None:
        return None
    return {"kind": "mark", "args": {"file": absolute(words[0]), "start": lines[0], "end": lines[1], "color": color}}


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    return f"marked: {args['file']}:{args['start']}-{args['end']} ({args['color']})"


COMMAND = Command(
    word="mark", usage="tabs ide mark <file> <start>-<end> [--color info|warn|ok]", door="actions", parse=_parse,
    show=_show)
