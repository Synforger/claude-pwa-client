"""`tabs ide calls <file>:<line>[:<column>] [--out]`: who calls the function at that place, or with `--out` what it
calls (one step of the call hierarchy). The functions in files this tab may not read are left out and counted."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import place_of
from backend.cli.ide_commands.path_rows import dropped_line, readable_rows, span
from backend.ide.hand_limits import wait_sec_of


def _parse(words: list[str]) -> dict | None:
    direction = "out" if words[1:] == ["--out"] else "in"
    place = place_of(words[0]) if len(words) == 1 or words[1:] == ["--out"] else None
    if place is None:
        return None
    file, line, column = place
    return {"kind": "calls", "args": {"file": file, "line": line, "column": column, "direction": direction}}


def _show(asked: dict, body: dict) -> str:
    rows, refused = readable_rows(body["result"]["calls"])
    dropped = body["result"].get("dropped", 0) + refused
    heading = "called by" if asked["args"]["direction"] == "in" else "calls"
    return "\n".join([f"{heading} {len(rows)}", *(f"{row['name']}  {span(row)}" for row in rows), *dropped_line(dropped)])


COMMAND = Command(
    word="calls", usage="tabs ide calls <file>:<line>[:<column>] [--out]", door="queries", parse=_parse, show=_show,
    wait_sec=wait_sec_of("calls"))
