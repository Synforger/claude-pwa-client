"""The hand `breakpoints`: ask the window for the breakpoints it has set, in every file."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import HandArgs


class BreakpointsArgs(HandArgs):
    """No field: the window answers with all of its breakpoints."""


HAND = Hand(kind="breakpoints", flow="query", args=BreakpointsArgs)
