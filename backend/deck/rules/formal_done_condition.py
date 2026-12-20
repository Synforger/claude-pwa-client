"""Whether a done condition says only that the row is done, with no place and no receiver ("the operator says it is done", "everything below is done", "it is finished"). A
condition that answers "what is put where, and who receives it" is not formal. The sentences that count as formal are the lines of `formal_done_conditions.txt` (the file is the
truth; nothing here names one, and no person's name is written in it: a `*` stands for whoever says it); a condition is formal when nothing is left of it once those sentences and the small words that join them are taken out. Pure over the text,
reading the file once. Used by `rules/why_end_rules.py`.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from backend.deck.rules.restated_purpose import normalized

PHRASES_FILE = Path(__file__).with_name("formal_done_conditions.txt")
# What replaces a formal sentence once it is found, so that what is left between two of them can be looked at.
SEPARATOR = "|"
# The mark in a line of the file for whoever says it, and what stands for it: up to eight characters (a role or a name), never a whole clause.
WILDCARD = "*"
WHOEVER = ".{1,8}"
# The small words and endings that join two formal sentences, or close one, and leave no place or receiver (compared after cleaning).
JOINING_WORDS = ("か", "と", "かつ", "または", "もしくは", "こと", "とき", "時", "です", "ます", "だ", "で", "が", "も", "を", "に")

JOINING_WORDS_LONGEST_FIRST = tuple(sorted(JOINING_WORDS, key=len, reverse=True))


@lru_cache(maxsize=1)
def formal_pattern() -> re.Pattern[str]:
    """The formal sentences of the file as one pattern, the longest line first (so that a long one is taken out before the shorter one it holds). A `*` in a line is `WHOEVER`."""
    lines = [line.strip() for line in PHRASES_FILE.read_text(encoding="utf-8").splitlines() if line.strip() and not line.lstrip().startswith("#")]
    built = []
    for line in sorted(lines, key=len, reverse=True):
        pieces = [normalized(piece) for piece in line.split(WILDCARD)]
        built.append(WHOEVER.join(re.escape(piece) for piece in pieces))
    return re.compile("|".join(built))


def is_formal(done_condition: str | None) -> bool:
    """Whether `done_condition` is made of formal sentences only (at least one, with nothing but joining words between and around them). An empty one is not
    (a missing condition is `missing_field:done_condition`)."""
    marked = normalized(done_condition)
    marked = formal_pattern().sub(SEPARATOR, marked)
    if SEPARATOR not in marked:
        return False
    return all(_only_joining_words(piece) for piece in marked.split(SEPARATOR) if piece)


def _only_joining_words(piece: str) -> bool:
    """Whether `piece` is nothing but joining words (the longest word is taken first, so that "かつ" is not read as "か" and a left-over "つ")."""
    rest = piece
    while rest:
        word = next((word for word in JOINING_WORDS_LONGEST_FIRST if rest.startswith(word)), None)
        if word is None:
            return False
        rest = rest[len(word):]
    return True
