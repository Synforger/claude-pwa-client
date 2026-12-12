"""`tabs ide notebook <file>`: the cells of a notebook file the window can open: the kind, language and text of each."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute
from backend.ide.hands.read_notebook import HAND


def _parse(words: list[str]) -> dict | None:
    return {"kind": HAND.kind, "args": {"file": absolute(words[0])}} if len(words) == 1 else None


def _show(_asked: dict, body: dict) -> str:
    cells = (body.get("result") or {}).get("cells") or []
    if not cells:
        return "no cells"
    return "\n".join(f"--- cell {cell.get('index')} ({cell.get('kind')}, {cell.get('language')})\n{cell.get('text', '')}"
                     for cell in cells)


COMMAND = Command(
    word="notebook", usage="tabs ide notebook <file>", door="queries", parse=_parse, show=_show,
    wait_sec=HAND.wait_sec)
