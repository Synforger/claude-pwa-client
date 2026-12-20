"""One notice owed to a tab and kept until it is delivered: what `Notice` says, plus the line's own id, when it was kept and how
many times it was tried. `to` is what the write named (a tab's id for a question of the operator's, a tier id for a wait
that ended); the mouth that sends decides which tab that is. Used by `store/pending_notice_rows.py` and
`service/pending_notice_service.py`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.notice import Notice


@dataclass(frozen=True, slots=True)
class PendingNotice:
    id: int
    notice: Notice
    created_at: str
    attempts: int = 0
