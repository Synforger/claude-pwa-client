"""`tabs ide find <glob> [--max N]`: the files in the window's folders whose path matches the glob, without those this
tab may not read."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.path_rows import dropped_line, readable_rows
from backend.ide.hand_limits import FIND_MAX_DEFAULT, FIND_MAX_LIMIT, wait_sec_of

#: The kind of the hand this command sends.
KIND = "find-files"


def _parse(words: list[str]) -> dict | None:
    if len(words) == 3 and words[1] == "--max":
        if not words[2].isascii() or not words[2].isdigit() or not 1 <= int(words[2]) <= FIND_MAX_LIMIT:
            return None
        limit = int(words[2])
    elif len(words) == 1:
        limit = FIND_MAX_DEFAULT
    else:
        return None
    return {"kind": KIND, "args": {"glob": words[0], "max": limit}}


def _show(_asked: dict, body: dict) -> str:
    result = body.get("result") or {}
    kept, refused = readable_rows([{"file": file} for file in result.get("files") or []])
    shown = [row["file"] for row in kept] or ["no files"]
    return "\n".join(shown + dropped_line(refused + int(result.get("dropped") or 0)))


COMMAND = Command(
    word="find", usage="tabs ide find <glob> [--max N]", door="queries", parse=_parse, show=_show,
    wait_sec=wait_sec_of(KIND))
