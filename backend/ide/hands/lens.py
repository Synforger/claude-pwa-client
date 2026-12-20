"""The hand `lens`: a text above a line of a file; a second one for the same line takes the first one's place."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs, Line


class LensArgs(HandArgs):
    file: AbsoluteFile
    line: Line
    text: str


HAND = Hand(kind="lens", flow="action", args=LensArgs)
