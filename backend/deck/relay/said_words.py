"""The operator's words a tab's write rests on, read from the tab's own conversation record: a quote (`--operator-quote`) found in what a person said there, or what
the operator last typed (`--operator-said`). The tab cannot make the words up. Used by `routes/deck.py` (a write of this machine's tab) and by `relay_route.py` (a write
of this machine's tab to a book the other machine keeps: the words are read here, where the tab is, and carried).
"""
from __future__ import annotations

import asyncio
from typing import Callable

from backend.deck.doors.operator_words import operator_quote_is_said, operator_words_of
from backend.deck.doors.refusal import raise_refused
from backend.deck.refused import Refused
from backend.deck.relay.relayed_caller import QUOTE, SAID, OperatorWords


async def checked_words(tab_id: str, last_said: bool | None, quote: str | None, *, quote_is_said: Callable[[str, str], bool] | None = None,
                        last_words: Callable[[str], str | None] | None = None) -> OperatorWords | None:
    """The words a write of the tab `tab_id` carries: with `quote` the backend looks for it in the conversation (`operator_quote_not_found` when it is not there); with
    `last_said` it reads what the operator last typed there (`no_operator_words` when it holds none). None when the write asks for none. `quote_is_said` and `last_words`
    are the readers of the record (the door of the tabs passes its own, which a test of the door replaces)."""
    quote_is_said = quote_is_said or operator_quote_is_said
    last_words = last_words or operator_words_of
    if quote is not None and quote.strip():
        if not await asyncio.to_thread(quote_is_said, tab_id, quote):
            raise_refused(Refused(["operator_quote_not_found"]))
        return OperatorWords(QUOTE, quote.strip())
    if last_said:
        words = await asyncio.to_thread(last_words, tab_id)
        if words is None:
            raise_refused(Refused(["no_operator_words"]))
        return OperatorWords(SAID, words)
    return None
