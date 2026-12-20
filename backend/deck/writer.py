"""Who writes a row: a kind (the operator or a tab), the id that goes into the record, for a tab the id of the tier it
works in (the id that `owner` and `assignee` hold), and the words of the operator that a tab's write carries. The mouth that
receives the write (HTTP, `tabs deck`) makes it;
`backend/deck/` records what it is given. Used by every write of `service/`.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from backend.deck.vocabulary import WriterKind

# The id Deck writes under when its own look at the machine closes a request (`service/check_service.py`); no tab has this id, the backend makes every tab's.
CHECK_WRITER_ID = "deck-check"


@dataclass(frozen=True, slots=True)
class Writer:
    """`id` is what the record keeps (a tab's id, or the operator's name); `tier` is the tab's tier id, which decides whose
    row it may close. `operator_said` is the operator's own words that the backend found for the write, never something the tab
    wrote and the backend did not check: the last thing the operator typed in the tab's conversation, or the words a tab quoted
    that the record of the conversation holds (`doors/operator_words.py`). A write that carries either is on the operator's word
    for the approval line (`rules/approval_line.py`). `quoted` says that the words are a quote the tab chose and the record holds:
    only those answer a row that needs a human's answer, since the last thing the operator typed may be about anything."""

    kind: WriterKind
    id: str
    tier: str | None = None
    operator_said: str | None = None
    quoted: bool = False

    @property
    def is_human(self) -> bool:
        return self.kind is WriterKind.HUMAN

    @property
    def is_check(self) -> bool:
        """Whether this is Deck's own look at the machine (`CHECK_WRITER`), which closes only a request whose `done_check` holds."""
        return self.kind is WriterKind.TAB and self.id == CHECK_WRITER_ID

    @property
    def answers_for_human(self) -> bool:
        """Whether the operator's own word is behind this write: the operator, or a tab that carries the operator's own words."""
        return self.is_human or bool(self.operator_said)

    @property
    def answers_human_row(self) -> bool:
        """Whether this write may answer or close a row that needs a human's answer: the operator, or a tab that quotes what the
        operator said."""
        return self.is_human or (self.quoted and bool(self.operator_said))

    def with_operator_said(self, said: str | None, *, quoted: bool = False) -> Writer:
        """The same writer carrying the words the operator said (none for a blank text); `quoted` for a quote found in the record."""
        words = said.strip() if said and said.strip() else None
        return replace(self, operator_said=words, quoted=quoted and words is not None)


CHECK_WRITER = Writer(WriterKind.TAB, CHECK_WRITER_ID)
