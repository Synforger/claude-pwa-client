"""The hands that read what the editor knows of one file: its symbols and its problems."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs


class FileArgs(HandArgs):
    file: AbsoluteFile


SYMBOLS = Hand(kind="symbols", flow="query", args=FileArgs)
PROBLEMS = Hand(kind="problems", flow="query", args=FileArgs)
