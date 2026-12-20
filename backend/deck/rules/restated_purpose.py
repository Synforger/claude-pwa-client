"""Whether a project's purpose only says its title, deliverable or done condition again. A purpose answers "why is this made, and who gets it"; a purpose that
repeats what the row already says answers nothing. Two looks, both over the text with its spaces and marks taken out: one text holds the other, or the
two share enough of their two-character pieces (Jaccard). Pure. Used by `rules/why_end_rules.py`.
"""
from __future__ import annotations

import unicodedata

from backend.deck.item import Item

# Pieces this long are compared: two characters, the shortest piece that is still a piece of a Japanese word.
GRAM_LENGTH = 2
# A text shorter than this after cleaning is not judged by holding (a one-word purpose "x" would be "held" by every title that has the letter).
MIN_HOLDING_CHARS = 6
# Two texts that share at least this part of their pieces (intersection over union) say the same thing. Chosen from the distribution of the project rows
# of the book at the day it was made (see the change record of unit 74): purposes that restate their row sit above it, purposes that give a reason below.
OVERLAP_THRESHOLD = 0.3


def normalized(text: str | None) -> str:
    """`text` as it is compared: width-folded, lower case, with every space and mark (anything that is not a letter or a digit) taken out."""
    folded = unicodedata.normalize("NFKC", text or "").lower()
    return "".join(char for char in folded if unicodedata.category(char)[0] in ("L", "N"))


def grams_of(text: str) -> set[str]:
    """The two-character pieces of an already cleaned text; a text of one character is its own piece."""
    if len(text) < GRAM_LENGTH:
        return {text} if text else set()
    return {text[start:start + GRAM_LENGTH] for start in range(len(text) - GRAM_LENGTH + 1)}


def overlap_of(first: str | None, second: str | None) -> float:
    """The Jaccard overlap of the two-character pieces of two texts (0 when either is empty)."""
    left, right = grams_of(normalized(first)), grams_of(normalized(second))
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def restates(purpose: str | None, other: str | None) -> bool:
    """Whether `purpose` says `other` again: the two are the same once cleaned, one holds the other (when the held one is long enough to mean something), or they overlap by `OVERLAP_THRESHOLD`."""
    wanted, said = normalized(purpose), normalized(other)
    if not wanted or not said:
        return False
    if wanted == said:
        return True
    shorter, longer = sorted((wanted, said), key=len)
    if len(shorter) >= MIN_HOLDING_CHARS and shorter in longer:
        return True
    return overlap_of(purpose, other) >= OVERLAP_THRESHOLD


def restated_by(item: Item) -> list[str]:
    """The names of the fields of `item` (title, deliverable, done condition) its purpose says again, in that order."""
    return [name for name in ("title", "deliverable", "done_condition") if restates(item.purpose, getattr(item, name))]
