"""Who writes a row: a kind (the operator or a tab), the id that goes into the record, for a tab the id of the tier it
works in (the id that `owner` and `assignee` hold), and the words of the operator it writes on the ground of. The mouth that
receives the write (HTTP, `tabs deck`) makes it;
`backend/deck/` records what it is given. Used by every write of `service/`.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from backend.deck.vocabulary import WriterKind


@dataclass(frozen=True, slots=True)
class Writer:
    """`id` is what the record keeps (a tab's id, or the operator's name); `tier` is the tab's tier id, which decides whose
    row it may close. `operator_said` is the operator's own words a tab writes on the ground of, for what a tab may not start by
    itself (`rules/approval_line.py`); whether it is ground enough is that file's to say."""

    kind: WriterKind
    id: str
    tier: str | None = None
    operator_said: str | None = None

    @property
    def is_human(self) -> bool:
        return self.kind is WriterKind.HUMAN

    def saying(self, operator_said: str | None) -> Writer:
        """The same writer, writing on the ground of the operator's words `operator_said` (none for a blank text)."""
        return replace(self, operator_said=operator_said.strip() if operator_said and operator_said.strip() else None)
