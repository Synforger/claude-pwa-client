"""The forms of words the commands of `tabs ide` share: a file made absolute from where the command runs, and a range
of lines. Imported by the files of the commands in this folder."""
from __future__ import annotations

import os
import re

_LINES = re.compile(r"([1-9]\d*)-([1-9]\d*)\Z")
_LINE = re.compile(r"[1-9]\d*\Z")


def absolute(file: str) -> str:
    """`file` as an absolute path: from the folder the command runs in when it is relative."""
    return os.path.abspath(os.path.expanduser(file))


def lines_of(text: str) -> tuple[int, int] | None:
    """`<start>-<end>` as the first and last line; None when it is not that or ends before it starts."""
    found = _LINES.match(text)
    if found is None or int(found[1]) > int(found[2]):
        return None
    return int(found[1]), int(found[2])


def line_of(text: str) -> int | None:
    """A line number counted from 1; None when `text` is not one."""
    return int(text) if _LINE.match(text) else None


def file_line_of(text: str) -> tuple[str, int] | None:
    """`<file>:<line>` as the file (made absolute) and the line; None when it is not that."""
    file, separator, line = text.rpartition(":")
    number = line_of(line)
    return (absolute(file), number) if separator and file and number is not None else None
