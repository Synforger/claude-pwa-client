"""The line a row keeps of the operator's own words when a tab wrote its answer with them (`tabs deck answer --operator-said`): the
words as the backend read them from the conversation, after whatever proof the row already holds. Pure. Used by
`service/item_service.py`.
"""
from __future__ import annotations

SAID_PREFIX = "operator said: "


def evidence_with_said(evidence: str | None, said: str) -> str:
    """`evidence` (what the row held) with a line of the operator's words after it."""
    line = f"{SAID_PREFIX}{said.strip()}"
    kept = (evidence or "").rstrip()
    return f"{kept}\n{line}" if kept else line
