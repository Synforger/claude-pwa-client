"""Who writes a row: a kind (the operator or a tab), the id that goes into the record, for a tab the id of the tier it
works in (the id that `owner` and `assignee` hold), and the words of the operator that a tab's write carries. The mouth that
receives the write (HTTP, `tabs deck`) makes it;
`backend/deck/` records what it is given. Used by every write of `service/`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.vocabulary import WriterKind


@dataclass(frozen=True, slots=True)
class Writer:
    """`id` is what the record keeps (a tab's id, or the operator's name); `tier` is the tab's tier id, which decides whose
    row it may close. `operator_said` is the last thing the operator typed in the tab's conversation, which the backend read
    from the record of that conversation (never something the tab wrote): a write that carries it may give a row that needs a
    human's answer the answer the operator said."""

    kind: WriterKind
    id: str
    tier: str | None = None
    operator_said: str | None = None

    @property
    def is_human(self) -> bool:
        return self.kind is WriterKind.HUMAN

    @property
    def answers_for_human(self) -> bool:
        """Whether this writer may give the answer of a row that needs a human's: the operator, or a tab that carries the
        operator's own words."""
        return self.is_human or bool(self.operator_said)

    def with_operator_said(self, said: str) -> Writer:
        """The same writer carrying the words the operator said."""
        return Writer(self.kind, self.id, self.tier, said)
