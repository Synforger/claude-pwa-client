"""The operator's own words in the conversation of a tab, for a write that is made with them (`tabs deck answer --operator-said`):
the last thing a person typed there, read from the record of the conversation by the same reader that `tabs send --operator-said`
uses, never from what the tab says. None when the work the tab is in was not begun by a person's words (a message of another
tab, an automatic hand-over) or the record cannot be read. Used by `routes/deck.py`.
"""
from __future__ import annotations

from backend.routes.agent_messages import last_operator_text
from backend.terminal.runner import jsonl_path_for_session


def operator_words_of(tab_id: str) -> str | None:
    """What the operator last typed in the conversation of the tab `tab_id`."""
    return last_operator_text(jsonl_path_for_session(tab_id))
