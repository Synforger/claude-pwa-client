"""`tabs ide lens <file>:<line> <text>`: put a text above that line in the window, in place of the one it had."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import place_of


def _parse(words: list[str]) -> dict | None:
    place = place_of(words[0]) if len(words) == 2 else None
    if place is None or place[2] is not None:
        return None
    file, line, _ = place
    return {"kind": "lens", "args": {"file": file, "line": line, "text": words[1]}}


def _show(asked: dict, _body: dict) -> str:
    return f"lens: {asked['args']['file']}:{asked['args']['line']}"


COMMAND = Command(word="lens", usage="tabs ide lens <file>:<line> <text>", door="actions", parse=_parse, show=_show)
