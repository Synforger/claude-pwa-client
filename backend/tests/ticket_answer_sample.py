"""The envelope an earlier conversation holds for an operator's answer to a ticket (`<ticket-answer>` with the operator's words
inside), as the tests read it from a record. The client no longer writes it; the records still carry it."""
from __future__ import annotations

from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING, plain_attr, plain_text


def ticket_answer_envelope(ticket: str, answer: str, *, closed: bool = False) -> str:
    """The notice of the client that gave `answer` to the tab holding `ticket`."""
    sentence = f"票 {ticket} への操作者の答えです。 全体は `tabs ticket show {ticket}`"
    if closed:
        sentence += "。 票は閉じています"
    return (f'{CLIENT_NOTICE_OPENING}\n<ticket-answer ticket="{plain_attr(ticket)}">\n'
            f"<operator-said>\n{plain_text(answer)}\n</operator-said>\n"
            f"{sentence}\n</ticket-answer>")
