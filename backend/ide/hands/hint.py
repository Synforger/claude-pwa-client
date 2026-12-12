"""The hand `hint`: a text inside a line of a file at a column; a second one at the same position takes the first one's place."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs, Line


class HintArgs(HandArgs):
    file: AbsoluteFile
    line: Line
    #: Counted from 1, in UTF-16 units as the editor counts.
    column: Line
    text: str


HAND = Hand(kind="hint", flow="action", args=HintArgs)
