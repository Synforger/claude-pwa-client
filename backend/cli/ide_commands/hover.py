"""`tabs ide hover <file>:<start>-<end> <text>`: show a text when the cursor is over those lines in the window, in place of the one it had."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute, lines_of


def _parse(words: list[str]) -> dict | None:
    if len(words) != 2:
        return None
    file, _, text = words[0].rpartition(":")
    lines = lines_of(text)
    if not file or lines is None:
        return None
    return {"kind": "hover", "args": {"file": absolute(file), "start": lines[0], "end": lines[1], "text": words[1]}}


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    return f"hover: {args['file']}:{args['start']}-{args['end']}"


COMMAND = Command(
    word="hover", usage="tabs ide hover <file>:<start>-<end> <text>", door="actions", parse=_parse, show=_show)
