"""`tabs ide scm <JSON file>`: set the files that wait for the operator's review in the window's Source Control view.
The file holds a list of `{"file": <path>, "note": <text>}`; the set replaces the one before, and `[]` takes it away."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute
from backend.cli.ide_commands.json_file import rows_in

#: The kind of the hand this command sends.
KIND = "scm-review"


def _parse(words: list[str]) -> dict | None:
    if len(words) != 1:
        return None
    rows = [{**row, "file": absolute(row["file"]) if isinstance(row.get("file"), str) else row.get("file")}
            for row in rows_in(words[0])]
    return {"kind": KIND, "args": {"files": rows}}


def _show(asked: dict, _body: dict) -> str:
    count = len(asked["args"]["files"])
    return f"set: {count} file{'' if count == 1 else 's'} waiting for review" if count else "set: none waiting for review"


COMMAND = Command(word="scm", usage="tabs ide scm <JSON file>", door="actions", parse=_parse, show=_show)
