"""`tabs ide decorate <file> <badge> [--tip <text>] [<file> <badge> [--tip <text>]]...`: put a badge of one or two
characters on those files in the editor's explorer. The files named replace the ones decorated before."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute

TIP_FLAG = "--tip"


def _parse(words: list[str]) -> dict | None:
    files: list[dict] = []
    position = 0
    while position < len(words):
        if len(words) - position < 2 or TIP_FLAG in words[position:position + 2]:
            return None
        entry = {"file": absolute(words[position]), "badge": words[position + 1]}
        position += 2
        if position < len(words) and words[position] == TIP_FLAG:
            if position + 1 >= len(words):
                return None
            entry["tooltip"] = words[position + 1]
            position += 2
        files.append(entry)
    return {"kind": "decorate", "args": {"files": files}} if files else None


def _show(asked: dict, _body: dict) -> str:
    return f"decorated: {len(asked['args']['files'])} file(s)"


COMMAND = Command(
    word="decorate",
    usage="tabs ide decorate <file> <badge> [--tip <text>] [<file> <badge> [--tip <text>]]...",
    door="actions", parse=_parse, show=_show)
