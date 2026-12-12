"""`tabs ide symbols <file>`: the symbols of a file (classes, functions, variables …) with their lines and the symbol
each is in. Only the file named is read, so the guard's judgement is not asked."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import single_file
from backend.ide.hand_limits import wait_sec_of


def _parse(words: list[str]) -> dict | None:
    file = single_file(words)
    return None if file is None else {"kind": "symbols", "args": {"file": file}}


def _show(_asked: dict, body: dict) -> str:
    symbols = body["result"]["symbols"]
    rows = (
        f"{symbol['start']}-{symbol['end']}  {symbol['kind']}  {symbol['name']}"
        + (f"  (in {symbol['parent']})" if symbol["parent"] else "")
        for symbol in symbols
    )
    return "\n".join([f"{len(symbols)} symbols", *rows])


COMMAND = Command(
    word="symbols", usage="tabs ide symbols <file>", door="queries", parse=_parse, show=_show,
    wait_sec=wait_sec_of("symbols"))
