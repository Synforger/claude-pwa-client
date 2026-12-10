"""The line a message sent from the side panel of VS Code carries at its end, and its removal where the operator's
words are read. Called by the operator's send doors (`terminal/routes.py`) and by `jsonl_predicates.operator_words_in`.

    [VS Code <window>: <path>:<start>-<end> 選択中]
    [VS Code <window>: <path> 見ている行 <start>-<end>]      when nothing is selected

The line holds a path and line numbers only, never what the file says. The screen takes the same shape off its bubbles
(`frontend/src/features/ide/`).
"""
from __future__ import annotations

import os
import re

from backend.ide.window_table import Place

# The first characters Claude Code's input treats specially (a command, a shell command, a memory): a line added to
# such a text becomes part of the command.
_COMMAND_HEADS = ("/", "!", "#")
# Only the last line of the shape, at the very end, with one of the two endings written here: a text that merely
# mentions "[VS Code ...]" stays as it is. The path may hold brackets of its own (`app/[id]/page.tsx`).
_ADDED_LINE = re.compile(
    r" \[VS Code (?:(?!\[VS Code )[^\n])*: (?:(?!\[VS Code )[^\n])*(?:選択中|見ている行 \d+-\d+)\]\s*\Z")
# A line break would turn the whole message into a paste, and a control character is a key to the terminal.
_CONTROL = re.compile("[\x00-\x1f\x7f-\x9f  ]")


def line_for(place: Place | None, text: str) -> str | None:
    """The line to add to the message `text` sent from a window at `place`; None when none is added: no connected
    window, a window that shows no file or reports no lines, or a text that is a command."""
    if place is None or place.file is None or text.lstrip().startswith(_COMMAND_HEADS):
        return None
    path = _from_home(place.file)
    if place.selection is not None:
        where = f"{path}:{place.selection.start}-{place.selection.end} 選択中"
    elif place.visible is not None:
        where = f"{path} 見ている行 {place.visible.start}-{place.visible.end}"
    else:
        return None
    return _CONTROL.sub(" ", f"[VS Code {place.name}: {where}]")


def without_ide_line(text: str) -> str:
    """`text` without the line added at its end, as the operator typed it."""
    return _ADDED_LINE.sub("", text)


def _from_home(path: str) -> str:
    home = os.path.expanduser("~").rstrip(os.sep)
    return "~" + path[len(home):] if home and path.startswith(home + os.sep) else path
