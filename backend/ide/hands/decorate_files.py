"""The hand `decorate`: put a short badge, with a tooltip, on the names of files in the editor's explorer."""
from __future__ import annotations

from typing import Annotated

from pydantic import Field

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs

#: The most code points of a badge: the editor draws no more than two.
BADGE_MAX_CODE_POINTS = 2


class DecoratedFile(HandArgs):
    file: AbsoluteFile
    badge: Annotated[str, Field(min_length=1, max_length=BADGE_MAX_CODE_POINTS)]
    tooltip: str | None = None


class DecorateArgs(HandArgs):
    files: list[DecoratedFile]


HAND = Hand(kind="decorate", flow="action", args=DecorateArgs)
