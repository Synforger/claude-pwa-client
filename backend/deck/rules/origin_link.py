"""The origin Deck writes by itself for a row that came from the operator's words: a link to the conversation of the tab that wrote the row, and the time it was written at. The
link is the one the client already opens (`/?ses=<tab id>`, which moves the screen to that tab); the time rides after it (`&at=`) so that whoever reads the row knows
which moment of the conversation it was made at. A row made from a meeting or a thread has its origin written by the tab (`--origin <URL>`) and is left as it is. Pure. Used by `routes/deck.py`.
"""
from __future__ import annotations

from typing import Any, Mapping
from urllib.parse import quote

from backend.deck.rules.required_fields import is_blank


def conversation_link(tab_id: str, at: str) -> str:
    """The link to the conversation of `tab_id` at the time `at` (ISO 8601 with its offset)."""
    return f"/?ses={quote(tab_id, safe='')}&at={quote(at, safe=':')}"


def with_conversation_origin(fields: Mapping[str, Any], tab_id: str | None, at: str, *, operator_words: bool) -> dict[str, Any]:
    """`fields` of a row a tab makes, with `origin` set to the link of the tab's conversation when the row came from the operator's words (it carries `request_text`, or the write carries the
    operator's words, `operator_words`) and the tab wrote no origin of its own. A row that is not from the operator's words, or one that has an origin, is returned as it is."""
    if not tab_id or not is_blank(fields.get("origin")):
        return dict(fields)
    if is_blank(fields.get("request_text")) and not operator_words:
        return dict(fields)
    return {**fields, "origin": conversation_link(tab_id, at)}
