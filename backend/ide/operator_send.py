"""What a message of the operator does to the link to VS Code. Called by the operator's send doors
(`terminal/routes.py`), which pass what the request named and how the send went.

A message decides the window its tab reaches: the one it names, or none when it names none. Only a message that went
in does (a kept one included): one that failed, or was dropped as a repeat, was not typed.
"""
from __future__ import annotations

from backend.ide import ide_line, window_table


def named_window(value: object) -> str | None:
    """The window a request names, None when it names none."""
    return value if window_table.is_window_id(value) else None


def line_from_window(window: str | None, text: str) -> str | None:
    """The line the message `text` sent from `window` gets at its end; None when there is none to add."""
    return None if window is None else ide_line.line_for(window_table.connected_place(window), text)


def note_sent(tab: str, window: str | None, result: dict) -> None:
    """The message sent to `tab` from `window` (None: from elsewhere) ended with the send's answer `result`."""
    if _went_in(result):
        window_table.speak(tab, window)


def with_ide_line(result: dict, window: str | None, added: str | None) -> dict:
    """The answer of a send that named a window also says the line that went in with it; any other answer is as it
    was."""
    if window is None:
        return result
    return {**result, "ide_line": added if _went_in(result) else None}


def _went_in(result: dict) -> bool:
    return bool(result.get("ok")) and not result.get("deduped")
