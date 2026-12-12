"""`tabs ide where`: the window's open file, the lines selected in it and the lines on screen, and the last hand the
window could not carry out."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command


def _parse(words: list[str]) -> dict | None:
    return {} if words == [] else None


def _show(_asked: dict, body: dict) -> str:
    def lines(found: dict | None) -> str:
        return f"{found['start']}-{found['end']}" if found else "none"

    shown = [
        f"window:    {body.get('name') or '(no name)'}",
        f"folder:    {body.get('folder') or 'none'}",
        f"file:      {body.get('file') or 'none'}",
        f"selection: {lines(body.get('selection'))}",
        f"visible:   {lines(body.get('visible'))}",
    ]
    failed = body.get("last_error")
    if failed:
        shown.append(f"last error: {failed.get('kind')}: {failed.get('message')}")
    return "\n".join(shown)


COMMAND = Command(word="where", usage="tabs ide where", door="place", parse=_parse, show=_show)
