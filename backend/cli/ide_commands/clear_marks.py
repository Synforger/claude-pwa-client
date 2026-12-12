"""`tabs ide clear <file>`: take every colour off the file in the window."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute


def _parse(words: list[str]) -> dict | None:
    return {"kind": "clear", "args": {"file": absolute(words[0])}} if len(words) == 1 else None


def _show(asked: dict, _body: dict) -> str:
    return f"cleared: {asked['args']['file']}"


COMMAND = Command(word="clear", usage="tabs ide clear <file>", door="actions", parse=_parse, show=_show)
