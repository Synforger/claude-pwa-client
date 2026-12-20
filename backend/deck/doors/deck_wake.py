"""Wake the screens when a book changes. A screen's connection holds an event from `subscribe` and builds the Deck picture again
when it is set (`routes/unified_stream.py`, the `deck` channel); every write that went through the backend calls `changed`
with the book, which moves the book's revision and sets the events, from whatever thread wrote it. The revisions are in
memory: a restart begins them again, and a screen that connects reads the whole picture anyway. Called by `routes/deck.py` and
`routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio

_events: set[asyncio.Event] = set()
_loop: asyncio.AbstractEventLoop | None = None
_revisions: dict[str, int] = {}


def subscribe() -> asyncio.Event:
    """A new event that `changed` sets. Called in the event loop (the loop `changed` hands to is the one it was called in)."""
    global _loop
    _loop = asyncio.get_running_loop()
    event = asyncio.Event()
    _events.add(event)
    return event


def unsubscribe(event: asyncio.Event) -> None:
    _events.discard(event)


def revisions() -> dict[str, int]:
    """The revision of each book that was written since the backend started."""
    return dict(_revisions)


def forget_all() -> None:
    """Forget the revisions (between tests)."""
    _revisions.clear()


def changed(book: str) -> None:
    """A write went into `book`: its revision moves and every subscribed event is set. Safe from any thread."""
    _revisions[book] = _revisions.get(book, 0) + 1
    loop = _loop
    if loop is None or not _events:
        return
    try:
        loop.call_soon_threadsafe(_set_all)
    except RuntimeError:
        # the loop is closed (the backend is stopping): there is no screen left to wake
        return


def _set_all() -> None:
    for event in list(_events):
        event.set()
