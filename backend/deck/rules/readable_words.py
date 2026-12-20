"""Words the operator cannot read: the names a tab keeps in its own head and writes into a question or a proposal as if the operator knew them. The operator
is asked in the words of the work, never by the number of a row, the hash of a commit, the number of a stocktaking or the name of a slip, so a text that holds
one is refused when it is put (`unreadable_words:<field>`, the words found are said with the refusal). Four kinds:

- the number of a row: `<book>#<number>` (`personal#87`) and `#<number>` (`#325`)
- the hash of a commit: seven or more hexadecimal digits that hold a letter and a digit (`89af0a9`)
- the number of a stocktaking: `P<number>-<number>` (`P3-76`)
- the name of a slip: `<company|home>-<six digits>-<number>` (`company-261212-28`)

A day (`12-20`), a time, a version (`v1.12.0`) and a port are none of them. Pure. Used by `rules/question_rules.py` and `rules/proposal_rules.py`.
"""
from __future__ import annotations

import re
from typing import Iterable, Mapping

# The number of a row, with the name of its book before it when there is one.
_ROW_NUMBER = re.compile(r"(?<![A-Za-z0-9_#])(?:[A-Za-z][A-Za-z0-9_-]*)?#\d+(?!\d)")
# A hash is lower case hexadecimal that holds at least one letter and one digit, not a part of a longer word or number (no `\b`: the letters of Japanese are word letters too).
HASH_PATTERN = re.compile(r"(?<![0-9A-Za-z])(?=[0-9a-f]*[0-9])(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}(?![0-9A-Za-z])")
_STOCKTAKING = re.compile(r"(?<![0-9A-Za-z])P\d+-\d+(?![0-9A-Za-z])")
_SLIP = re.compile(r"(?<![0-9A-Za-z])(?:company|home)-\d{6}-\d+(?![0-9A-Za-z])")

_KINDS = (_ROW_NUMBER, HASH_PATTERN, _STOCKTAKING, _SLIP)


def unreadable_words(text: str | None) -> list[str]:
    """The words of `text` the operator cannot read, each once, in the order they stand; empty when there are none."""
    found: list[tuple[int, str]] = []
    for kind in _KINDS:
        found += [(match.start(), match.group()) for match in kind.finditer(text or "")]
    return list(dict.fromkeys(word for _, word in sorted(found)))


def unreadable_problems(texts: Mapping[str, str | Iterable[str] | None]) -> list[str]:
    """`unreadable_words:<field>` for each field of `texts` (the name of the field, its text or its sentences) that holds a word the operator cannot read,
    and the words found after it (`unreadable_words:<field>:<word>,<word>`), so that the refusal says which to write again."""
    problems: list[str] = []
    for name, value in texts.items():
        parts = [value] if value is None or isinstance(value, str) else list(value)
        words = list(dict.fromkeys(word for part in parts for word in unreadable_words(part)))
        if words:
            problems.append(f"unreadable_words:{name}:{','.join(words)}")
    return problems
