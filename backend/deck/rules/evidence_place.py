"""Whether the proof written with a done names a place the thing can be found at: a URL, a path, the hash of a commit or the number of a pull request. A proof that only says
"done" cannot be followed by whoever receives the work. Pure over the text. Used by `rules/why_end_rules.py`.
"""
from __future__ import annotations

import re

from backend.deck.rules.readable_words import HASH_PATTERN

_URL = re.compile(r"https?://\S+")
# A path: one that starts at the root, at the home folder or at the folder it is in (`/a/b`, `~/a`, `./a`), a file with its ending below a folder (`backend/deck/item.py`), or three folders deep.
_PATH = re.compile(
    r"(?<![\w/.])(?:~|\.{1,2})?/[\w.\-]+(?:/[\w.\-]+)*"
    r"|(?<![\w/.])[\w.\-]+(?:/[\w.\-]+)*/[\w\-]+\.\w{1,8}(?![\w/])"
    r"|(?<![\w/.])[\w\-]+(?:/[\w.\-]+){2,}"
)
# The number of a pull request: `PR 730`, `PR #730`, `pull/730`, and a bare `#730` that is not a row's (a row of a book is `personal#12`, never a place).
_PULL_REQUEST = re.compile(r"(?i)\bPR\s*#?\d+|pull/\d+|(?<![\w#-])#\d+")


def names_a_place(evidence: str | None) -> bool:
    """Whether `evidence` holds a URL, a path, the hash of a commit or the number of a pull request."""
    text = evidence or ""
    return any(pattern.search(text) for pattern in (_URL, _PATH, HASH_PATTERN, _PULL_REQUEST))
