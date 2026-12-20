"""`tabs ide diff <file> <proposal file> [--title <title>]`: show the file beside the text of the proposal file in the
window. Nothing is written to either file."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute
from backend.cli.ide_commands.json_file import read_text, refuse_over_size


def _parse(words: list[str]) -> dict | None:
    if len(words) == 4 and words[2] == "--title":
        title, words = words[3], words[:2]
    else:
        title = None
    if len(words) != 2:
        return None
    args = {"file": absolute(words[0]), "proposal": read_text(words[1], "proposal file", _too_large(words[1]))}
    if title is not None:
        args["title"] = title
    asked = {"kind": "diff", "args": args}
    refuse_over_size(asked, _too_large(words[1]))
    return asked


def _too_large(path: str) -> str:
    return f"tabs: the proposal in {path} is too large to show: the window takes at most 1 MB"


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    return f"proposed: {args['file']}" + (f" ({args['title']})" if "title" in args else "")


COMMAND = Command(
    word="diff", usage="tabs ide diff <file> <proposal file> [--title <title>]", door="actions", parse=_parse,
    show=_show)
