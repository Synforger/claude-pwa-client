"""The hand `open`: show a file in the window, at a line or the lines from a line."""
from __future__ import annotations

from typing import Self

from pydantic import model_validator

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs, Line


class OpenArgs(HandArgs):
    file: AbsoluteFile
    start: Line
    end: Line | None = None

    @model_validator(mode="after")
    def _ends_where_it_starts_unless_told(self) -> Self:
        if self.end is None:
            self.end = self.start
        if self.end < self.start:
            raise ValueError("end must not be before start")
        return self


def _flat(args: dict) -> dict:
    return {"kind": "open", **args, "color": None}


HAND = Hand(kind="open", flow="action", args=OpenArgs, flat=_flat)
