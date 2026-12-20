"""`tabs ide problems <file>`: the errors, warnings and hints the editor shows for a file. Only the file named is read,
so the guard's judgement is not asked."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import single_file
from backend.ide.hand_limits import wait_sec_of


def _parse(words: list[str]) -> dict | None:
    file = single_file(words)
    return None if file is None else {"kind": "problems", "args": {"file": file}}


def _show(_asked: dict, body: dict) -> str:
    problems = body["result"]["problems"]
    rows = (
        f"{problem['start']}-{problem['end']}  {problem['severity']}  "
        + (f"[{problem['source']}] " if problem["source"] else "")
        + problem["message"]
        for problem in problems
    )
    return "\n".join([f"{len(problems)} problems", *rows])


COMMAND = Command(
    word="problems", usage="tabs ide problems <file>", door="queries", parse=_parse, show=_show,
    wait_sec=wait_sec_of("problems"))
