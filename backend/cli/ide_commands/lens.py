"""`tabs ide lens <file>:<line> <text>`: put a text above that line in the window, in place of the one it had."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute, line_of


def _parse(words: list[str]) -> dict | None:
    if len(words) != 2:
        return None
    file, _, text = words[0].rpartition(":")
    line = line_of(text)
    if not file or line is None:
        return None
    return {"kind": "lens", "args": {"file": absolute(file), "line": line, "text": words[1]}}


def _show(asked: dict, _body: dict) -> str:
    return f"lens: {asked['args']['file']}:{asked['args']['line']}"


COMMAND = Command(word="lens", usage="tabs ide lens <file>:<line> <text>", door="actions", parse=_parse, show=_show)
