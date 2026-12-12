"""The hand `note`: put a note of the tab beside a line of a file in the window, where the operator can reply to it."""
from __future__ import annotations

import hashlib
from typing import Annotated

from pydantic import Field, computed_field

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs, Line

#: How many characters of the digest of the place name a note.
ID_CHARS = 12


class NoteArgs(HandArgs):
    """What the tab writes. The window also gets `id`, which is computed here, and `tab`, which the backend adds."""

    file: AbsoluteFile
    line: Line
    text: Annotated[str, Field(min_length=1)]

    @computed_field  # type: ignore[prop-decorator]  # pydantic's documented form; mypy does not know it
    @property
    def id(self) -> str:
        """The place of the note, `<file>:<line>`, shortened: a note put at the same place replaces the one there."""
        return hashlib.sha256(f"{self.file}:{self.line}".encode()).hexdigest()[:ID_CHARS]


HAND = Hand(kind="note", flow="action", args=NoteArgs, adds_tab=True)
