"""`tabs ide`: read and mark the VS Code window the operator last spoke to this tab from.

    tabs ide where              the window's open file, the lines selected in it and the lines on screen
    tabs ide open <file>:<line>
                                open the file in the window, at that line
    tabs ide mark <file> <start>-<end> [--color info|warn|ok]
                                colour those lines in the window (info unless told)
    tabs ide clear <file>       take every colour off the file

`tabs.py` reads the command word and hands the rest here with its way of calling the backend. The doors are
`GET /sessions/{tab}/ide` and `POST /sessions/{tab}/ide/actions` (`backend/routes/ide.py`); the tab that asks is
`PWA_SID`. A file may be given from the folder the command runs in. A failure goes to stderr as `tabs: <reason>` and
the command ends with 1.
"""
from __future__ import annotations

import os
import re
import sys
import urllib.parse
from collections.abc import Callable

USAGE = ("tabs ide where | tabs ide open <file>:<line> | "
         "tabs ide mark <file> <start>-<end> [--color info|warn|ok] | tabs ide clear <file>")
COLORS = ("info", "warn", "ok")
#: What each refusal of the doors means for the one who asked.
REFUSALS = {
    "ide_not_from_vscode": ("VS Code の横の欄から話しかけられていません "
                            "(backend の再起動でも外れます。次に横の欄から話すと戻ります)"),
    "ide_window_gone": "話しかけられた VS Code の窓が今つながっていません (窓を閉じたか、拡張が切れています)",
}
_LINES = re.compile(r"([1-9]\d*)-([1-9]\d*)\Z")


def run(argv: list[str], call: Callable[..., tuple[int, object]]) -> int:
    """Run `tabs ide` with `argv` (= the words after `ide`)."""
    asked = _parse(argv)
    if asked is None:
        print(f"usage: {USAGE}", file=sys.stderr)
        return 2
    tab = os.environ.get("PWA_SID")
    if not tab:
        print("tabs: ide works only inside a tab of the client (PWA_SID is not set)", file=sys.stderr)
        return 1
    door = f"/sessions/{urllib.parse.quote(tab)}/ide"
    status, body = call(door) if not asked else call(f"{door}/actions", asked)
    if status != 200 or not isinstance(body, dict):
        print(f"tabs: {_reason(status, body)}", file=sys.stderr)
        return 1
    print(_done(asked) if asked else _where(body))
    return 0


def _parse(argv: list[str]) -> dict | None:
    """The form of the action `argv` asks for, {} for `where`, None when it asks for nothing this command does."""
    if argv == ["where"]:
        return {}
    word, rest = (argv[0], argv[1:]) if argv else ("", [])
    if word == "open" and len(rest) == 1:
        return _open(rest[0])
    if word == "mark" and len(rest) == 2:
        return _mark(rest[0], rest[1], COLORS[0])
    if word == "mark" and len(rest) == 4 and rest[2] == "--color" and rest[3] in COLORS:
        return _mark(rest[0], rest[1], rest[3])
    if word == "clear" and len(rest) == 1:
        return {"kind": "clear", "file": _absolute(rest[0])}
    return None


def _open(target: str) -> dict | None:
    file, _, line = target.rpartition(":")
    if not file or not re.match(r"[1-9]\d*\Z", line):
        return None
    return {"kind": "open", "file": _absolute(file), "start": int(line), "end": int(line)}


def _mark(file: str, lines: str, color: str) -> dict | None:
    found = _LINES.match(lines)
    if found is None or int(found[1]) > int(found[2]):
        return None
    return {"kind": "mark", "file": _absolute(file), "start": int(found[1]), "end": int(found[2]), "color": color}


def _absolute(file: str) -> str:
    return os.path.abspath(os.path.expanduser(file))


def _reason(status: int, body: object) -> str:
    detail = body.get("detail") if isinstance(body, dict) else None
    code = detail.get("code") if isinstance(detail, dict) else None
    if code in REFUSALS:
        return f"[{code}] {REFUSALS[code]}"
    message = detail.get("message") if isinstance(detail, dict) else detail
    return f"VS Code の口が断りました [{code or status}]: {message}"


def _where(body: dict) -> str:
    def lines(found: dict | None) -> str:
        return f"{found['start']}-{found['end']}" if found else "none"

    return "\n".join((
        f"window:    {body.get('name') or '(no name)'}",
        f"folder:    {body.get('folder') or 'none'}",
        f"file:      {body.get('file') or 'none'}",
        f"selection: {lines(body.get('selection'))}",
        f"visible:   {lines(body.get('visible'))}",
    ))


def _done(asked: dict) -> str:
    if asked["kind"] == "clear":
        return f"cleared: {asked['file']}"
    if asked["kind"] == "open":
        return f"opened: {asked['file']}:{asked['start']}"
    return f"marked: {asked['file']}:{asked['start']}-{asked['end']} ({asked['color']})"
