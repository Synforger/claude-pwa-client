"""The hands that find the places of a name in a file: where it is defined, used, implemented and typed."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs, Line


class PlaceArgs(HandArgs):
    """A place in a file: the line counts from 1, and the column (counted from 1, in UTF-16 units) is the first
    character that is not a space when it is left out."""

    file: AbsoluteFile
    line: Line
    column: Line | None = None


HANDS = tuple(
    Hand(kind=kind, flow="query", args=PlaceArgs)
    for kind in ("definition", "references", "implementation", "type-definition")
)
