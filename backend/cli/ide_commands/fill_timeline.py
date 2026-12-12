"""`tabs ide timeline <file> <JSON file>`: set the rows the tab puts in the Timeline of the file in the window. The JSON
file holds a list of `{"at": <ISO 8601 date and time with its zone>, "label": <text>, "detail": <text>}`; the set
replaces the one before for that file, and `[]` takes it away."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute
from backend.cli.ide_commands.json_file import rows_in

#: The kind of the hand this command sends.
KIND = "timeline"


def _parse(words: list[str]) -> dict | None:
    if len(words) != 2:
        return None
    return {"kind": KIND, "args": {"file": absolute(words[0]), "items": rows_in(words[1])}}


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    return f"set: {len(args['items'])} row(s) in the Timeline of {args['file']}"


COMMAND = Command(
    word="timeline", usage="tabs ide timeline <file> <JSON file>", door="actions", parse=_parse, show=_show)
