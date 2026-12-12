"""The hand `diff`: show a file beside a proposal for it, which is a text only the window holds."""
from __future__ import annotations

import os
from typing import Self

from pydantic import model_validator

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs


class DiffArgs(HandArgs):
    file: AbsoluteFile
    proposal: str
    title: str | None = None

    @model_validator(mode="after")
    def _named_after_the_file_unless_told(self) -> Self:
        if not self.title:
            self.title = f"{os.path.basename(self.file)} (proposal)"
        return self


HAND = Hand(kind="diff", flow="action", args=DiffArgs)
