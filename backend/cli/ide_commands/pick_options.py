"""`tabs ide pick <title> <option>... [--multi]`: ask the operator to choose among the options in the editor, and print
what they chose. The wait is as long as the hand's row says."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.ide.hands.pick_options import PICK_WAIT_SEC

MULTI_FLAG = "--multi"


def _parse(words: list[str]) -> dict | None:
    multi = MULTI_FLAG in words
    rest = [word for word in words if word != MULTI_FLAG]
    if len(rest) < 2:
        return None
    return {"kind": "pick", "args": {"title": rest[0], "options": rest[1:], "multi": multi}}


def _show(_asked: dict, body: dict) -> str:
    picked = body.get("result", {}).get("picked") if isinstance(body.get("result"), dict) else None
    if picked is None:
        return "picked: none (the operator closed the list)"
    return "\n".join(f"picked: {option}" for option in picked) or "picked: nothing"


COMMAND = Command(
    word="pick", usage="tabs ide pick <title> <option>... [--multi]", door="queries", parse=_parse, show=_show,
    wait_sec=PICK_WAIT_SEC)
