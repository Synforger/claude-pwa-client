"""`tabs ide hover <file>:<start>-<end> <text>`: show a text when the cursor is over those lines in the window, in place of the one it had."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import span_of


def _parse(words: list[str]) -> dict | None:
    span = span_of(words[0]) if len(words) == 2 else None
    if span is None:
        return None
    file, start, end = span
    return {"kind": "hover", "args": {"file": file, "start": start, "end": end, "text": words[1]}}


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    return f"hover: {args['file']}:{args['start']}-{args['end']}"


COMMAND = Command(
    word="hover", usage="tabs ide hover <file>:<start>-<end> <text>", door="actions", parse=_parse, show=_show)
