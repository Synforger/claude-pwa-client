"""The hand `notebook`: ask the window for the cells of a notebook file: the kind, language and text of each."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs


class NotebookArgs(HandArgs):
    file: AbsoluteFile


HAND = Hand(kind="notebook", flow="query", args=NotebookArgs)
