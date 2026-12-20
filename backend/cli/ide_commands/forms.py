"""The forms of words the commands of `tabs ide` share: a file made absolute from where the command runs, a range of
lines, and a place (`<file>:<line>`, `<file>:<line>:<column>`, `<file>:<start>-<end>`). Imported by the files of the commands in this folder."""
from __future__ import annotations

import os
import re

_LINES = re.compile(r"([1-9]\d*)-([1-9]\d*)\Z")


def absolute(file: str) -> str:
    """`file` as an absolute path: from the folder the command runs in when it is relative."""
    return os.path.abspath(os.path.expanduser(file))


def lines_of(text: str) -> tuple[int, int] | None:
    """`<start>-<end>` as the first and last line; None when it is not that or ends before it starts."""
    found = _LINES.match(text)
    if found is None or int(found[1]) > int(found[2]):
        return None
    return int(found[1]), int(found[2])


_PLACE = re.compile(r"(.+?):([1-9]\d*)(?::([1-9]\d*))?\Z")


def place_of(text: str) -> tuple[str, int, int | None] | None:
    """`<file>:<line>[:<column>]` as the absolute file, the line and the column (None when it is left out); None when
    it is not that."""
    found = _PLACE.match(text)
    if found is None:
        return None
    return absolute(found[1]), int(found[2]), int(found[3]) if found[3] else None


def span_of(text: str) -> tuple[str, int, int] | None:
    """`<file>:<start>-<end>` as the absolute file and the first and last line; None when it is not that."""
    file, _, lines_text = text.rpartition(":")
    lines = lines_of(lines_text)
    if not file or lines is None:
        return None
    return absolute(file), lines[0], lines[1]


def single_file(words: list[str]) -> str | None:
    """The one file `words` name, made absolute; None when they are not exactly one word, or the word is an option
    (`--help`): a file whose name begins with `--` is written `./--name`."""
    return absolute(words[0]) if len(words) == 1 and words[0] and not words[0].startswith("--") else None
