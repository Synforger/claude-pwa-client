"""A value of an answer as one line of output. Imported by the files of the commands in this folder that print what the
window holds (a condition, a variable, the name of a task)."""
from __future__ import annotations


def one_line(text: object) -> str:
    """`text` with its line breaks written out, so that one row of an answer is one line of output."""
    return str(text).replace("\r", "").replace("\n", "\\n")
