"""Whether the words of a write can be written down at all: a text that holds a lone surrogate (half of a pair, which a shell or a
paste leaves behind when it breaks a character) has no UTF-8 form, so the guard's file, the database and the record could not
hold it. Pure; used by `doors/write_check.py`.
"""
from __future__ import annotations

SURROGATES_FIRST = 0xD800
SURROGATES_LAST = 0xDFFF
AROUND_CHARS = 8


def lone_surrogate_at(text: str) -> int | None:
    """The place (0-based, in characters) of the first lone surrogate of `text`, None when there is none."""
    for place, character in enumerate(text):
        if SURROGATES_FIRST <= ord(character) <= SURROGATES_LAST:
            return place
    return None


def around(text: str, place: int) -> str:
    """The characters near `place`, written as Python writes them (`ascii`), so that the broken one can be seen and found."""
    return ascii(text[max(0, place - AROUND_CHARS):place + AROUND_CHARS])
