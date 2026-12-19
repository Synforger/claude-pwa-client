"""The doors of the tickets that no longer write. What they did is done in Deck now, so each door answers `ticket_moved_to_deck`
with the Deck command that does it (`docs/reference/tickets.md`): opening a ticket (`new`), adding to it (`add`), handing it to a
tab (`pass`), putting it in front of the operator (`ask`), the line that told a tab of the other machine a ticket was handed to it (`notify`), taking that question back (`withdraw`), the operator's answer and what
reads or marks it (`answer`), the operator's asking for a decision to be undone (`overturn`) and closing it (`close`). What a
ticket holds stays readable (`show`, `mine`, the list).

Called first by the HTTP doors in `routes/tickets.py`, before any other check of the form; `tabs ticket` prints the sentence as the
backend gave it, so the words live here and nowhere else.
"""
from __future__ import annotations

from backend._common.errors import raise_error

CODE = "ticket_moved_to_deck"
STATUS = 410

#: The door's word as `tabs ticket` names it -> what to use in Deck instead
SENTENCES: dict[str, str] = {
    "new": "票を新しく開く口は畳みました。 頼みは、 担当を付けた依頼にして `tabs deck add subtask` で書いてください",
    "add": "票へ書き足す口は畳みました。 進みと決めは、 持っている行へ `tabs deck set` で書いてください",
    "pass": ("票を渡す口は畳みました。 渡す頼みは、 担当を付けた依頼にして `tabs deck add subtask` で書き、 知らせは `tabs send` で送ってください"),
    "notify": "票を渡した知らせの口は畳みました。 渡す頼みは、 担当を付けた依頼にして `tabs deck add subtask` で書き、 知らせは `tabs send` で送ってください",
    "ask": "操作者への問いは Deck に移りました。 `tabs deck ask` で出してください",
    "withdraw": "操作者への問いを下ろす口は畳みました。 操作者が別の所で答えた問いは、 Deck の行に `tabs deck answer` で答えを書いてください",
    "answer": "操作者の答えは Deck の行に移りました。 操作者は「あなたの番」の画面で答え、 タブは `tabs deck answer` で答えを写します",
    "overturn": "決めを戻すよう求める口は畳みました。 決めは Deck の行にあり、 操作者は「あなたの番」の画面で答えます",
    "close": "票を閉じる口は畳みました。 終えた仕事は、 持っている行を `tabs deck done` で閉じてください",
}


def refuse(word: str) -> None:
    """Answer the door `word` (= a key of `SENTENCES`) with `ticket_moved_to_deck`."""
    raise_error(STATUS, CODE, SENTENCES[word], door=word)
