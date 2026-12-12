"""`tabs ide breakpoints`: the breakpoints the window has set, without those in files this tab may not read."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.one_line import one_line
from backend.cli.ide_commands.path_rows import dropped_line, readable_rows
from backend.ide.hand_limits import wait_sec_of

#: The kind of the hand this command sends.
KIND = "breakpoints"


def _parse(words: list[str]) -> dict | None:
    return {"kind": KIND, "args": {}} if words == [] else None


def _show(_asked: dict, body: dict) -> str:
    result = body.get("result") or {}
    kept, refused = readable_rows(result.get("breakpoints") or [])
    shown = []
    for row in kept:
        condition = f"  if {one_line(row['condition'])}" if row.get("condition") else ""
        shown.append(f"{row['file']}:{row.get('line')}{condition}{'' if row.get('enabled', True) else '  (disabled)'}")
    if not shown:
        shown.append("no breakpoints")
    shown += dropped_line(refused + int(result.get("dropped") or 0))
    return "\n".join(shown)


COMMAND = Command(
    word="breakpoints", usage="tabs ide breakpoints", door="queries", parse=_parse, show=_show,
    wait_sec=wait_sec_of(KIND))
