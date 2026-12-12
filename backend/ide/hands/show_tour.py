"""The hand `tour`: show a path through files, one step for each place and what to say about it, as a tree."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs, Line


class TourStep(HandArgs):
    file: AbsoluteFile
    line: Line
    text: str


class TourArgs(HandArgs):
    title: str
    steps: list[TourStep]


HAND = Hand(kind="tour", flow="action", args=TourArgs)
