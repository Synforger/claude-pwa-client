"""The parts the `args` of a hand are written from: the base of every hand's args, and the types the hands share
(an absolute path, a line). Imported by the files of the hands in this folder."""
from __future__ import annotations

import os
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


class HandArgs(BaseModel):
    """The base of the args of a hand. A field the hand does not name is refused, and a value is never converted from
    another type (a line is a JSON integer, not a text that reads as one)."""

    model_config = ConfigDict(extra="forbid", strict=True)


def _absolute(path: str) -> str:
    if not os.path.isabs(path):
        raise ValueError("must be an absolute path")
    return path


#: A file as the window takes it: the command makes a relative path absolute before it asks.
AbsoluteFile = Annotated[str, AfterValidator(_absolute)]
#: A line of a file, counted from 1.
Line = Annotated[int, Field(ge=1)]
