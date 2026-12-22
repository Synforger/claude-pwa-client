"""The guard's judgement of a write that is carried to the other machine, made here before it goes: the words of the body (and the operator's words it rests on) are
judged as a message to the place of the book (`RemoteBook.place`, a folder of this machine, with no boundary), as `routes/deck.py` judges a write of a book kept here.
The other machine judges the words again by its own door. Pure but for the guard call. Used by `relay_route.py`.
"""
from __future__ import annotations

from typing import Any

from backend.deck.book_declaration import RemoteBook
from backend.deck.doors.write_check import check_write
from backend.deck.relay.relayed_caller import OperatorWords

#: The keys of a body that name something and say no words (who writes, the book, the time a record keeps).
NO_WORDS_KEYS = frozenset({"tab", "book", "at"})
SEPARATOR = "\n\n"


def words_of_body(body: Any) -> list[str]:
    """Every text in `body` (nested lists and objects), except the values of the keys that say no words."""
    if isinstance(body, str):
        return [body.strip()] if body.strip() else []
    if isinstance(body, list):
        return [text for part in body for text in words_of_body(part)]
    if isinstance(body, dict):
        return [text for key, part in body.items() if key not in NO_WORDS_KEYS for text in words_of_body(part)]
    return []


async def judge_write(remote: RemoteBook, body: Any, words: OperatorWords | None) -> None:
    """Judge the words of a write for the place of `remote`. Nothing is judged for no words. Raises the guard's refusal (`deck_refused`)."""
    texts = words_of_body(body) + ([words.text] if words else [])
    await check_write(remote.place, SEPARATOR.join(texts))
