"""The hand `review`: put a list of problems on lines of a file, in place of the list it had."""
from __future__ import annotations

from typing import Literal

from backend.ide.hands._hand import Hand
from backend.ide.hands.line_span import LineSpan
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs


class ReviewItem(LineSpan):
    severity: Literal["error", "warning", "info", "hint"]
    message: str


class ReviewArgs(HandArgs):
    file: AbsoluteFile
    items: list[ReviewItem]


HAND = Hand(kind="review", flow="action", args=ReviewArgs)
