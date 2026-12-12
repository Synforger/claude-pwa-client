"""Who writes a row: a kind (the operator or a tab), the id that goes into the record, and, for a tab, the id of the tier it
works in (the id that `owner` and `assignee` hold). The mouth that receives the write (HTTP, `tabs deck`) makes it;
`backend/deck/` records what it is given. Used by every write of `service/`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.vocabulary import WriterKind


@dataclass(frozen=True, slots=True)
class Writer:
    """`id` is what the record keeps (a tab's id, or the operator's name); `tier` is the tab's tier id, which decides whose
    row it may close."""

    kind: WriterKind
    id: str
    tier: str | None = None

    @property
    def is_human(self) -> bool:
        return self.kind is WriterKind.HUMAN
