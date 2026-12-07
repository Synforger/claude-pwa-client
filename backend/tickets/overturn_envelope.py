"""The message the client types into the tab that holds a ticket when the operator asks, from the ticket screen, for a decision
the tab went on with to be undone. The first line is the one the client's own notices begin with, so a reader can tell the
operator did not type it. It names the ticket, the decision (= the first two of its three lines are what was decided and how
to undo it) and the operator's word when there is one.

Used by `answer_delivery.py`.
"""
from __future__ import annotations

import re

from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING as OPENING
from backend.jsonl.jsonl_predicates import plain_attr, plain_text

TAG = "ticket-overturn"
_OWN_TAG = re.compile(rf"<(/?){TAG}")


def _safe(text: str) -> str:
    """`text` (= words the client did not write) with anything that looks like this envelope's tag, or another of the client's,
    made harmless."""
    return _OWN_TAG.sub(r"&lt;\1" + TAG, plain_text(text))


def overturn_text(ticket: str, decided: str, undo: str, word: str, *, closed: bool = False) -> str:
    """The words the tab is told: the ticket, what was decided, how to undo it, and the operator's word (= left out when the
    operator gave none). `closed` says the ticket closed before this arrived."""
    said = f" / 操作者の一言: {_safe(word)}" if word.strip() else ""
    closing = "。 票は閉じています" if closed else ""
    return f"票 {ticket} の決めを操作者が戻すよう求めました: {_safe(decided)} / 戻し方: {_safe(undo)}{said}{closing}"


def overturn_envelope(ticket: str, decided: str, undo: str, word: str, *, closed: bool = False) -> str:
    """The message that tells the tab the operator asked for the decision to be undone. `ticket` is an id (= safe in a tag)."""
    return f'{OPENING}\n<{TAG} ticket="{plain_attr(ticket)}">\n{overturn_text(ticket, decided, undo, word, closed=closed)}\n</{TAG}>'
