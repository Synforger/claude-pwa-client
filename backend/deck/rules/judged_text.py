"""The words of a write that the guard is asked about: every field of a row that holds free text, and the lines a write adds
by itself (a reason, a proof, an answer). Dates, numbers and flags carry no words. Pure. Used by the mouths that judge a write
before they make it (`doors/write_check.py`).
"""
from __future__ import annotations

from typing import Any, Mapping

# The fields of a row that are text anyone reads.
TEXT_FIELDS = (
    "title", "description", "purpose", "owner", "assignee", "counterpart_tab", "waiting_on", "wait_condition", "deliverable",
    "done_condition", "done_evidence", "deadline_with", "conclusion", "recommendation", "answer", "cancel_reason",
)
# The fields that hold a list of texts.
LIST_FIELDS = ("candidates",)
SEPARATOR = "\n\n"


def judged_text(fields: Mapping[str, Any], *extra: str | None) -> str:
    """The text to judge: the text fields of `fields` that hold words, then each of `extra` (a reason, a proof, a label's
    name, an answer), by blank lines. Empty when there is no word at all."""
    parts: list[str] = []
    for name in TEXT_FIELDS:
        value = fields.get(name)
        if isinstance(value, str) and value.strip():
            parts.append(value.strip())
    for name in LIST_FIELDS:
        for value in fields.get(name) or ():
            if isinstance(value, str) and value.strip():
                parts.append(value.strip())
    parts.extend(text.strip() for text in extra if isinstance(text, str) and text.strip())
    return SEPARATOR.join(parts)
