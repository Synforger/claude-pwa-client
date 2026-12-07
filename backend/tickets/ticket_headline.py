"""What a ticket says first: the first paragraph of the newest line that opened, added to or closed it with words
(= where the work is now), the question and the recommendation while it waits for the operator, and the time and cost
written once it closed. Pure: no file, no clock. Called by `ticket_service.py`, `ticket_operator.py` (the operator's
screen) and `cli/ticket.py` (`show`).
"""
from __future__ import annotations

from backend.tickets import ticket_entry
from backend.tickets.ticket_index import WAITING_OPERATOR

#: The kinds of line whose first paragraph says where the work is (a close only when it was given words: its conclusion)
NOW_KINDS = (ticket_entry.OPENED, ticket_entry.ADDED, ticket_entry.CLOSED)


def _says_now(entry: dict) -> bool:
    if entry.get("kind") not in NOW_KINDS or not (entry.get("tab") or entry.get(ticket_entry.HIDDEN)):
        return False
    return entry.get("kind") != ticket_entry.CLOSED or bool(first_paragraph(entry.get("text"))) or bool(entry.get(ticket_entry.HIDDEN))


def first_paragraph(text: object) -> str:
    """The lines of `text` up to its first blank line ("" when it has none or is not text)."""
    lines: list[str] = []
    for line in (text.strip().splitlines() if isinstance(text, str) else []):
        if not line.strip():
            break
        lines.append(line.rstrip())
    return "\n".join(lines)


def one_line(text: str) -> str:
    """A paragraph as one line of plain text (= for a list and for a terminal): bold and heading marks are dropped."""
    return " ".join(line.strip().lstrip("#").strip() for line in text.splitlines()).replace("**", "")


def _last(entries: list[dict], kinds: tuple[str, ...]) -> int:
    return next((index for index in range(len(entries) - 1, -1, -1) if entries[index].get("kind") in kinds), -1)


def head_of(entries: list[dict], status: str) -> dict:
    """`{"now", "now_at", "ask", "tally"}` for the head of a ticket. `now_at` is the `at` of the line `now` was taken from ("" when
    there is no `now`: the screen leaves `now` out when a decision's frame stands for that line). `ask` is `{"text", "recommend"}` while the ticket waits for the
    operator, else None; `now` is then given only when it was written after the question. `tally` is the text of the line
    the client wrote when the ticket closed, else None."""
    # a tab's line, or one this reader may not read (= saying an older line is the newest would mislead); never the client's
    now_at = next((index for index in range(len(entries) - 1, -1, -1) if _says_now(entries[index])), -1)
    asked_at = _last(entries, (ticket_entry.ASKED,)) if status == WAITING_OPERATOR else -1
    now = first_paragraph(entries[now_at].get("text")) if now_at >= 0 and now_at > asked_at else ""
    ask = None
    if asked_at >= 0:
        asked = entries[asked_at]
        ask = {"text": first_paragraph(asked.get("text")), "recommend": first_paragraph(asked.get("recommend"))}
    tallied = _last(entries, (ticket_entry.TALLY,))
    return {"now": now, "now_at": str(entries[now_at].get("at", "")) if now else "", "ask": ask, "tally": str(entries[tallied].get("text", "")) if tallied >= 0 else None}


def headline(entries: list[dict], status: str) -> str:
    """The head in one line: the question while the ticket waits for the operator, else where the work is."""
    head = head_of(entries, status)
    return one_line(head["ask"]["text"] if head["ask"] else head["now"])
