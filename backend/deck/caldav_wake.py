"""Wake the CalDAV patrol when Deck's own events change, so that a change reaches the calendar outside without waiting for the
next look. The patrol (`caldav_loop.py`) holds an event from `subscribe` and looks again when it is set; `request_pass` sets it, from
whatever thread wrote. Several requests before a look are one look. Called by `service/calendar_service.py`.
"""
from __future__ import annotations

import asyncio

_event: asyncio.Event | None = None
_loop: asyncio.AbstractEventLoop | None = None


def subscribe() -> asyncio.Event:
    """The event `request_pass` sets. Called in the event loop that waits for it; a later call takes the place of an earlier one."""
    global _event, _loop
    _loop = asyncio.get_running_loop()
    _event = asyncio.Event()
    return _event


def request_pass() -> None:
    """Ask for a look at the calendars outside now. Safe from any thread; nothing happens when no patrol runs."""
    event, loop = _event, _loop
    if event is None or loop is None:
        return
    try:
        loop.call_soon_threadsafe(event.set)
    except RuntimeError:
        # the loop is closed (the backend is stopping): there is no patrol left to wake
        return
