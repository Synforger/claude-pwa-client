"""The hand `review-clear`: take the problems, lenses, hints and hovers off one file, or off every file when none is named."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs


class ReviewClearArgs(HandArgs):
    file: AbsoluteFile | None = None


HAND = Hand(kind="review-clear", flow="action", args=ReviewClearArgs)
