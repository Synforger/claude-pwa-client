"""`tabs ide diff <file> <proposal file> [--title <title>]`: show the file beside the text of the proposal file in the
window. Nothing is written to either file."""
from __future__ import annotations

import json

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute

#: What a hand may weigh as the backend reads it (`MAX_BODY_BYTES` of `backend/routes/ide.py`), said here before the
#: backend has to refuse it.
MAX_BODY_BYTES = 1024 * 1024


def _parse(words: list[str]) -> dict | None:
    if len(words) == 4 and words[2] == "--title":
        title, words = words[3], words[:2]
    else:
        title = None
    if len(words) != 2:
        return None
    args = {"file": absolute(words[0]), "proposal": _proposal_in(words[1])}
    if title is not None:
        args["title"] = title
    asked = {"kind": "diff", "args": args}
    # The size the backend reads is the JSON the call sends, in which a quote or a non-ASCII letter weighs more.
    if len(json.dumps(asked).encode()) > MAX_BODY_BYTES:
        raise _too_large(words[1])
    return asked


def _too_large(path: str) -> SystemExit:
    return SystemExit(f"tabs: the proposal in {path} is too large to show: the window takes at most 1 MB")


def _proposal_in(path: str) -> str:
    try:
        with open(absolute(path), "rb") as proposal:
            content = proposal.read(MAX_BODY_BYTES + 1)
    except OSError as refused:
        raise SystemExit(f"tabs: cannot read the proposal file {path}: {refused.strerror}") from None
    if len(content) > MAX_BODY_BYTES:
        raise _too_large(path)
    try:
        return content.decode()
    except UnicodeDecodeError:
        raise SystemExit(f"tabs: the proposal file {path} is not UTF-8 text") from None


def _show(asked: dict, _body: dict) -> str:
    args = asked["args"]
    return f"proposed: {args['file']}" + (f" ({args['title']})" if "title" in args else "")


COMMAND = Command(
    word="diff", usage="tabs ide diff <file> <proposal file> [--title <title>]", door="actions", parse=_parse,
    show=_show)
