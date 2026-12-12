"""The hand `scm-review`: set the files that wait for the operator's review in the window's Source Control view, each
with a note of the tab's. The set replaces the one before; an empty set takes the group away."""
from __future__ import annotations

from typing import Annotated

from pydantic import Field

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs

#: The most files one set holds, and the longest note of a file.
SCM_FILE_LIMIT = 500
SCM_NOTE_CHARS = 500


class ScmFile(HandArgs):
    file: AbsoluteFile
    note: Annotated[str, Field(max_length=SCM_NOTE_CHARS)]


class ScmReviewArgs(HandArgs):
    files: Annotated[list[ScmFile], Field(max_length=SCM_FILE_LIMIT)]


HAND = Hand(kind="scm-review", flow="action", args=ScmReviewArgs)
