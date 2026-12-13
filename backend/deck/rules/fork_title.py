"""The name of a fork Deck makes: the task it works for, then what it talks about (`<task> › <subject>`), each part at most
`PART_CHARS` long, so that the list says what the fork is for in the operator's own words and not what kind of tab it is (a fork is
marked by the ⑂ the screen draws). Pure. Used by `doors/fork_door.py` and `doors/talk_fork_door.py`.
"""
from __future__ import annotations

from typing import Optional

PART_CHARS = 40
JOINER = " › "


def fork_title(task_title: Optional[str], subject: Optional[str], fallback: str) -> str:
    """`<task> › <subject>` of the parts that are there; `fallback` (cut to a part's length) when neither is."""
    parts = [_cut(part) for part in (task_title, subject) if part and part.strip()]
    return JOINER.join(parts) if parts else _cut(fallback)


def _cut(text: str) -> str:
    return " ".join(text.split())[:PART_CHARS]
