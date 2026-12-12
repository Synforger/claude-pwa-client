"""The hand `mark`: colour lines of a file in the window."""
from __future__ import annotations

from typing import Literal, Self

from pydantic import model_validator

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs, Line

DEFAULT_COLOR = "info"


class MarkArgs(HandArgs):
    file: AbsoluteFile
    start: Line
    end: Line
    color: Literal["info", "warn", "ok"] | None = None

    @model_validator(mode="after")
    def _ends_after_it_starts(self) -> Self:
        if self.end < self.start:
            raise ValueError("end must not be before start")
        if self.color is None:
            self.color = DEFAULT_COLOR
        return self


def _flat(args: dict) -> dict:
    return {"kind": "mark", **args}


HAND = Hand(kind="mark", flow="action", args=MarkArgs, flat=_flat)
