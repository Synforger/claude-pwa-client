"""The hand `note-clear`: take the notes of tabs off one file of the window, or off every file."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs


class ClearNotesArgs(HandArgs):
    file: AbsoluteFile | None = None


HAND = Hand(kind="note-clear", flow="action", args=ClearNotesArgs)
