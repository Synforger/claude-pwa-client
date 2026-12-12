"""`tabs ide open <file>:<line>`: open the file in the window, at that line."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import place_of


def _parse(words: list[str]) -> dict | None:
    place = place_of(words[0]) if len(words) == 1 else None
    if place is None or place[2] is not None:
        return None
    file, line, _ = place
    return {"kind": "open", "args": {"file": file, "start": line, "end": line}}


def _show(asked: dict, _body: dict) -> str:
    return f"opened: {asked['args']['file']}:{asked['args']['start']}"


COMMAND = Command(word="open", usage="tabs ide open <file>:<line>", door="actions", parse=_parse, show=_show)
