"""`tabs ide def|refs|impl|type <file>:<line>[:<column>]`: where the name at that place is defined, used, implemented
and typed, as the editor's language servers find it. The places in files this tab may not read are left out and
counted."""
from __future__ import annotations

from collections.abc import Callable

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import place_of
from backend.cli.ide_commands.path_rows import dropped_line, readable_rows, span
from backend.ide.hand_limits import wait_sec_of

#: The word of the command → the kind of the hand it asks.
KINDS = {"def": "definition", "refs": "references", "impl": "implementation", "type": "type-definition"}


def _parse(kind: str) -> Callable[[list[str]], dict | None]:
    def parse(words: list[str]) -> dict | None:
        place = place_of(words[0]) if len(words) == 1 else None
        if place is None:
            return None
        file, line, column = place
        return {"kind": kind, "args": {"file": file, "line": line, "column": column}}

    return parse


def _show(_asked: dict, body: dict) -> str:
    rows, refused = readable_rows(body["result"]["locations"])
    dropped = body["result"].get("dropped", 0) + refused
    return "\n".join([f"{len(rows)} places", *map(span, rows), *dropped_line(dropped)])


COMMANDS = tuple(
    Command(
        word=word, usage=f"tabs ide {word} <file>:<line>[:<column>]", door="queries", parse=_parse(kind), show=_show,
        wait_sec=wait_sec_of(kind))
    for word, kind in KINDS.items()
)
