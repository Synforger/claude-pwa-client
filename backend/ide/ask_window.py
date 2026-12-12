"""A tab's question to its window: the query goes to the window the tab reaches, and the answer comes back to the tab.
Called by the door of `tabs ide` for the queries (`routes/ide.py`)."""
from __future__ import annotations

import asyncio

from backend.ide import query_table, window_table
from backend.ide.hands import Hand
from backend.ide.query_table import NoAnswer, QueryFailed, Unsupported


async def ask(tab: str, hand: Hand, args: dict) -> object:
    """The result the window of `tab` answers to the query of `hand` with the checked `args`. Raises
    `window_table.NoWindow`, `window_table.ExtensionOld`, `query_table.Busy` and `query_table.WindowLeft` for what
    stopped it, and `NoAnswer`, `Unsupported` or `QueryFailed` for what the window did not give."""
    window = window_table.spoken_window(tab).window
    if window_table.protocol_of(window) < window_table.CURRENT_PROTOCOL:
        raise window_table.ExtensionOld(window)
    query_id, answered = query_table.open_query(window)
    try:
        window_table.send_query(tab, window_table.QueryFrame(query_id, hand.kind, args))
        answer = await asyncio.wait_for(answered, hand.wait_sec)
    except asyncio.TimeoutError:
        window_table.cancel_query(window, query_id)
        raise NoAnswer(tab) from None
    except asyncio.CancelledError:
        window_table.cancel_query(window, query_id)
        raise
    finally:
        query_table.close_query(query_id)
    if answer.get("error") == "unsupported":
        raise Unsupported(hand.kind)
    if answer.get("error") == "failed":
        raise QueryFailed(str(answer.get("message", "")))
    return answer.get("result")
