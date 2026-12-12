"""The hand `hover`: a text shown when the cursor is over lines of a file; a second one for the same lines takes the first one's place."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.line_span import LineSpan
from backend.ide.hands.shared_args import AbsoluteFile


class HoverArgs(LineSpan):
    file: AbsoluteFile
    text: str


HAND = Hand(kind="hover", flow="action", args=HoverArgs)
