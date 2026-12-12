"""The three doors of the tickets that no longer write: opening a ticket (`new`), handing one to a tab (`pass`) and putting one
in front of the operator (`ask`). What they did is done in Deck now, so each door answers `ticket_moved_to_deck` with the
Deck command that does it (`docs/reference/tickets.md`).

Called first by the HTTP doors in `routes/tickets.py`, before any other check of the form; `tabs ticket` prints the sentence as the
backend gave it, so the words live here and nowhere else.
"""
from __future__ import annotations

from backend._common.errors import raise_error

CODE = "ticket_moved_to_deck"
STATUS = 410

#: The door's word as `tabs ticket` names it -> what to use in Deck instead
SENTENCES: dict[str, str] = {
    "new": "票を新しく開く口は畳みました。 頼みは、 担当を付けたサブタスクにして `tabs deck add` で書いてください",
    "pass": ("票を渡す口は畳みました。 渡す頼みは、 担当を付けたサブタスクにして `tabs deck add` で書き、 知らせは `tabs send` で送ってください"),
    "ask": "操作者への問いは Deck に移りました。 `tabs deck ask` で出してください",
}


def refuse(word: str) -> None:
    """Answer the door `word` (= `new`, `pass` or `ask`) with `ticket_moved_to_deck`."""
    raise_error(STATUS, CODE, SENTENCES[word], door=word)
