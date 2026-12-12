"""The message the client types into the tab that holds a ticket when the operator's answer (or the asking for a decision to be
undone) holds what the tab may not read: the message check stopped the words, so the tab is told in one line that an answer came
and is not given the words. The first line is the one the client's own notices begin with, so a reader can tell the operator did
not type it. The answer stays in the ticket.

Used by `answer_delivery.py`.
"""
from __future__ import annotations

from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING as OPENING
from backend.jsonl.jsonl_predicates import plain_attr

TAG = "ticket-answer-withheld"


def withheld_text(ticket: str, *, closed: bool = False) -> str:
    """The one line the tab is told. `closed` says the ticket closed before this arrived."""
    closing = "。 票は閉じています" if closed else ""
    return f"票 {ticket} に操作者の答えが届きましたが、 読めない境界の中身を含むので、 画面で読んでください{closing}"


def withheld_envelope(ticket: str, *, closed: bool = False) -> str:
    """The message that tells the tab the operator's answer came and was not typed. `ticket` is an id (= safe in a tag)."""
    return f'{OPENING}\n<{TAG} ticket="{plain_attr(ticket)}">\n{withheld_text(ticket, closed=closed)}\n</{TAG}>'
