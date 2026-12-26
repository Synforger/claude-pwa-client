"""The words of a write that the guard is asked about: every field of a row that holds free text, and the lines a write adds
by itself (a reason, a proof, an answer). Dates, numbers and flags carry no words, and neither does a field that holds only the
client's own fixed words (`CLIENT_WORDS`): they are not the tab's, so the guard is not asked about them. The tiers of `owner`, `assignee` and `reviewer`
are judged as the book keeps them (`PartyForm.written`): a reader of a book with a boundary is shown the outward name of a tier, never a word of
its folder path that the guard keeps out of the place. Pure. Used by the mouths that judge a write
before they make it (`doors/write_check.py`).
"""
from __future__ import annotations

from typing import Any, Mapping

from backend.deck.rules.party_form import IDENTITY, PartyForm

# The fields of a row that are text anyone reads.
TEXT_FIELDS = (
    "title", "description", "purpose", "owner", "assignee", "counterpart_tab", "waiting_on", "wait_condition", "deliverable",
    "done_condition", "done_evidence", "reviewer", "review_note", "deadline_with", "conclusion", "since_last", "now_state", "recommendation", "answer", "cancel_reason", "request_text", "next_step", "origin", "for_whom", "due_follows", "overview",
)
# The fields that hold a tier id, which the book keeps in its own form.
TIER_FIELDS = ("owner", "assignee", "reviewer")
# The fields that hold a list of texts.
LIST_FIELDS = ("candidates", "outcomes")
SEPARATOR = "\n\n"
# The done condition of the request a moved ticket's question is made into (`deck/ticket_move/row_draft.py`): the client's own words.
ASK_DONE_CONDITION = "Deck のこの行に操作者が答えを書いた"
# The fixed words the client writes into a field by itself.
CLIENT_WORDS = frozenset({ASK_DONE_CONDITION})


def judged_text(fields: Mapping[str, Any], *extra: str | None, parties: PartyForm = IDENTITY) -> str:
    """The text to judge: the text fields of `fields` that hold words of the tab's (the tiers of `owner`, `assignee` and `reviewer` as `parties`, the
    form of the book, writes them), then each of `extra` (a reason, a proof, a label's name, an answer), by blank lines. Empty when there is
    no word at all."""
    parts: list[str] = []
    for name in TEXT_FIELDS:
        value = fields.get(name)
        if isinstance(value, str) and value.strip() and value.strip() not in CLIENT_WORDS:
            parts.append((parties.written(value.strip()) if name in TIER_FIELDS else value).strip())
    for name in LIST_FIELDS:
        for value in fields.get(name) or ():
            if isinstance(value, str) and value.strip():
                parts.append(value.strip())
    parts.extend(text.strip() for text in extra if isinstance(text, str) and text.strip())
    return SEPARATOR.join(parts)
