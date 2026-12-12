"""`tabs ide note <file>:<line> <text>`: put a note beside that line in the window, where the operator can reply to it.
`tabs ide note --clear [<file>]`: take the notes off the file, or off every file."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute, place_of

CLEAR_FLAG = "--clear"


def _parse(words: list[str]) -> dict | None:
    if words and words[0] == CLEAR_FLAG:
        if len(words) > 2:
            return None
        return {"kind": "note-clear", "args": {"file": absolute(words[1])} if len(words) == 2 else {}}
    place = place_of(words[0]) if words else None
    text = " ".join(words[1:]).strip()
    if place is None or place[2] is not None or not text:
        return None
    return {"kind": "note", "args": {"file": place[0], "line": place[1], "text": text}}


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    if asked["kind"] == "note-clear":
        return f"notes cleared: {args.get('file', 'every file')}"
    return f"noted: {args['file']}:{args['line']}"


COMMAND = Command(
    word="note", usage=f"tabs ide note <file>:<line> <text> | {CLEAR_FLAG} [<file>]", door="actions",
    parse=_parse, show=_show)
