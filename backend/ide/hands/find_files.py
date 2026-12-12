"""The hand `find-files`: ask the window for the files in its folders whose path matches a glob. The glob is read from
the window's folders (a relative glob), so it names no absolute path and no `..`."""
from __future__ import annotations

import re
from typing import Annotated

from pydantic import AfterValidator, Field

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import HandArgs

#: The longest glob, the most files one answer holds, and how many it holds when the tab does not say.
GLOB_CHARS = 500
FIND_MAX_LIMIT = 200
FIND_MAX_DEFAULT = 100
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _relative_glob(glob: str) -> str:
    if _CONTROL.search(glob):
        raise ValueError("must hold no control character")
    if glob.startswith(("/", "\\", "~")) or re.match(r"[A-Za-z]:", glob):
        raise ValueError("must be relative to the window's folders, not an absolute path")
    if ".." in re.split(r"[/\\]", glob):
        raise ValueError("must not hold a .. part")
    return glob


class FindFilesArgs(HandArgs):
    glob: Annotated[str, Field(min_length=1, max_length=GLOB_CHARS), AfterValidator(_relative_glob)]
    max: Annotated[int, Field(ge=1, le=FIND_MAX_LIMIT)] = FIND_MAX_DEFAULT


HAND = Hand(kind="find-files", flow="query", args=FindFilesArgs)
