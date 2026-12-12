"""The lines a hand names: a first line and a last line that is not before it. The base of the args of `review`'s items and of `hover`."""
from __future__ import annotations

from typing import Self

from pydantic import model_validator

from backend.ide.hands.shared_args import HandArgs, Line


class LineSpan(HandArgs):
    start: Line
    end: Line

    @model_validator(mode="after")
    def _ends_after_it_starts(self) -> Self:
        if self.end < self.start:
            raise ValueError("end must not be before start")
        return self
