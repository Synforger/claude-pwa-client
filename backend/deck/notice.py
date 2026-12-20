"""Whom to tell after a write: the tab (`to`) that holds a row whose block was lifted, or whose question the operator
answered. `backend/deck/` only says who; the mouth that took the write sends it. Returned by `service/`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.vocabulary import NoticeKind


# A notice of a decision says which proposal and, after this line break, the operator's sentence written with the decision (none when the break is not there).
NOTE_BREAK = "\n"


@dataclass(frozen=True, slots=True)
class Notice:
    kind: NoticeKind
    to: str
    item_id: int
    detail: str = ""
