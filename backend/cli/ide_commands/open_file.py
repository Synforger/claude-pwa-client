"""`tabs ide open <file>:<line>`: open the file in the window, at that line."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute, line_of


def _parse(words: list[str]) -> dict | None:
    if len(words) != 1:
        return None
    file, _, text = words[0].rpartition(":")
    line = line_of(text)
    if not file or line is None:
        return None
    return {"kind": "open", "args": {"file": absolute(file), "start": line, "end": line}}


def _show(asked: dict, _body: dict) -> str:
    return f"opened: {asked['args']['file']}:{asked['args']['start']}"


COMMAND = Command(word="open", usage="tabs ide open <file>:<line>", door="actions", parse=_parse, show=_show)
