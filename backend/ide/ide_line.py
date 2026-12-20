"""The line a message sent from the side panel of VS Code carries at its end, and its removal where the operator's
words are read. Called by the operator's send doors (`terminal/routes.py`) and by `jsonl_predicates.operator_words_in`.

    [VS Code <window>: <path>:<start>-<end> 選択中]
    [VS Code <window>: <path> 見ている行 <start>-<end>]      when nothing is selected
    [VS Code <window>: <path> プレビュー]                    when a Markdown preview of the file is in front
    [VS Code <window>]                                        when no file is known: nothing open, a terminal, a diff

A message sent from the side panel always carries one of the four, so that the operator sees it came from there. The
line holds a path and line numbers only, never what the file says. The screen takes the same shapes off its bubbles
(`frontend/src/features/ide/`).
"""
from __future__ import annotations

import os
import re

from backend.ide.window_table import Place

# The first characters Claude Code's input treats specially (a command, a shell command, a memory): a line added to
# such a text becomes part of the command.
_COMMAND_HEADS = ("/", "!", "#")
# Only the last line of the shape, at the very end, in one of the four forms written here: a text that merely mentions
# "[VS Code ...]" stays as it is. The path may hold brackets of its own (`app/[id]/page.tsx`). The form with the window
# alone has no ": " in the name, so that "[VS Code proj: メモ]" typed at the end stays.
_ADDED_LINE = re.compile(
    r" \[VS Code (?:"
    r"(?:(?!\[VS Code )[^\n])*: (?:(?!\[VS Code )[^\n])*(?:選択中|プレビュー|見ている行 \d+-\d+)"
    r"|(?:(?!\[VS Code |: )[^\n])*"
    r")\]\s*\Z")
# A line break would turn the whole message into a paste, and a control character is a key to the terminal.
_CONTROL = re.compile("[\x00-\x1f\x7f-\x9f  ]")


def line_for(place: Place | None, text: str) -> str | None:
    """The line to add to the message `text` sent from a window at `place`; None when none is added: no connected
    window, or a text that is a command. A window that shows no file (or reports no lines for it) gets its name alone."""
    if place is None or text.lstrip().startswith(_COMMAND_HEADS):
        return None
    where = _where(place)
    return _CONTROL.sub(" ", f"[VS Code {place.name}{': ' + where if where else ''}]")


def without_ide_line(text: str) -> str:
    """`text` without the line added at its end, as the operator typed it."""
    return _ADDED_LINE.sub("", text)


def _where(place: Place) -> str | None:
    """What the window shows of its file, None when there is nothing to say."""
    if place.file is None:
        return None
    path = _from_home(place.file)
    if place.preview:
        return f"{path} プレビュー"
    if place.selection is not None:
        return f"{path}:{place.selection.start}-{place.selection.end} 選択中"
    if place.visible is not None:
        return f"{path} 見ている行 {place.visible.start}-{place.visible.end}"
    return None


def _from_home(path: str) -> str:
    home = os.path.expanduser("~").rstrip(os.sep)
    return "~" + path[len(home):] if home and path.startswith(home + os.sep) else path
