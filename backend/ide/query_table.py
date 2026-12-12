"""The queries sent to windows that wait for an answer: a query is open from the moment a tab's question goes to its
window until the answer comes, the wait is over or the window leaves. Written by `ask_window.py` and by the door the
extension answers at (`routes/ide.py`); `window_table.py` ends the queries of a window that left.

In memory only, like the table of windows.
"""
from __future__ import annotations

import asyncio
import secrets
from dataclasses import dataclass


#: The most queries one window may have waiting at once.
MAX_OPEN_PER_WINDOW = 4


class NoAnswer(Exception):
    """The window did not answer in time."""


class WindowLeft(Exception):
    """The window left (closed, or lost its stream) before it answered."""


class Busy(Exception):
    """The window already has `MAX_OPEN_PER_WINDOW` queries waiting."""


class Unsupported(Exception):
    """The window's extension does not take this kind of query."""


class QueryFailed(Exception):
    """The window took the query and could not carry it out; `message` is what VS Code said."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class UnknownQuery(Exception):
    """No query of this window waits under this id: it never was, it was answered, or its wait is over."""


@dataclass(frozen=True)
class _Open:
    window: str
    answer: asyncio.Future


_open: dict[str, _Open] = {}


def open_query(window: str) -> tuple[str, asyncio.Future]:
    """A query to `window` begins: → its id and the future that holds its answer, `{result}` or `{error, message}`.
    Raises `Busy`."""
    if sum(found.window == window for found in _open.values()) >= MAX_OPEN_PER_WINDOW:
        raise Busy(window)
    query_id = secrets.token_urlsafe(16)
    answer = asyncio.get_running_loop().create_future()
    _open[query_id] = _Open(window, answer)
    return query_id, answer


def close_query(query_id: str) -> None:
    """The query is over, however it ended."""
    _open.pop(query_id, None)


def answer(window: str, query_id: str, body: dict) -> None:
    """`window` answered the query `query_id` with `body`. Raises `UnknownQuery`."""
    found = _open.get(query_id)
    if found is None or found.window != window or found.answer.done():
        raise UnknownQuery(query_id)
    found.answer.set_result(body)


def end_window(window: str) -> None:
    """The window left: the queries waiting for it end, and are not sent again when it comes back."""
    for found in _open.values():
        if found.window == window and not found.answer.done():
            found.answer.set_exception(WindowLeft(window))
