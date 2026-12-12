"""The hand `debug-state`: ask the window where the debugger is stopped, and for the variables when it is stopped in
the file named."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs


class DebugStateArgs(HandArgs):
    file: AbsoluteFile


HAND = Hand(kind="debug-state", flow="query", args=DebugStateArgs)
