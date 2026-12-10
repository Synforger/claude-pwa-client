"""The VS Code windows the backend knows, and the window each tab was last spoken to from. Written by the doors of the
editor extension (`routes/ide.py`) and by the operator's send doors (`terminal/routes.py`); read by `tabs ide`'s doors.

A window is alive only while its stream of actions is connected. A row that is not connected is kept for
`KEEP_UNCONNECTED_SEC`, so that an extension that reconnects finds it, and is dropped after that.

A tab reaches a window only while both point at each other: the operator's last message to the tab came from it, and
the last message sent from it went to that tab.

In memory only: after a restart of the backend the extension connects and reports its place again, and a tab gets its
window back with the next message sent from it.
"""
from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass

#: How long a row that is not connected is kept.
KEEP_UNCONNECTED_SEC = 60.0
#: The codes of the two refusals of `spoken_window`.
NOT_FROM_VSCODE = "ide_not_from_vscode"
WINDOW_GONE = "ide_window_gone"
#: What ends a window's stream of actions when it is put in its queue.
END = object()
# An id the extension makes (a UUID), loosely: it goes into a URL path and keys the table.
_WINDOW_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")


@dataclass(frozen=True)
class LineRange:
    """Lines of a file, counted from 1, both ends included."""

    start: int
    end: int


@dataclass(frozen=True)
class Place:
    """Where the operator is in a window. `file` is None when the window shows no file (no editor, an untitled one, a
    diff)."""

    name: str
    folder: str
    file: str | None
    selection: LineRange | None
    visible: LineRange | None


@dataclass(frozen=True)
class SpokenWindow:
    """The window a tab reaches now. `place` is None until the window reported one; `placed_at` is when (epoch
    seconds) it last did."""

    window: str
    place: Place | None
    placed_at: float | None


class NoWindow(Exception):
    """The tab reaches no window; `code` says why."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class _Row:
    unconnected_since: float
    place: Place | None = None
    placed_at: float | None = None
    actions: asyncio.Queue | None = None
    last_tab: str | None = None


_rows: dict[str, _Row] = {}
# tab id → the window its last message of the operator came from
_window_of_tab: dict[str, str] = {}


def is_window_id(value: object) -> bool:
    """Whether `value` can name a window."""
    return isinstance(value, str) and _WINDOW_ID.match(value) is not None


def save_place(window: str, place: Place) -> None:
    """Keep `place` as the window's latest."""
    row = _row(window)
    row.place, row.placed_at = place, time.time()
    if row.actions is None:
        row.unconnected_since = time.monotonic()


def connect(window: str) -> asyncio.Queue:
    """The window's stream of actions opened: → the queue it sends from. A stream the window had before is ended."""
    row = _row(window)
    if row.actions is not None:
        row.actions.put_nowait(END)
    row.actions = asyncio.Queue()
    return row.actions


def disconnect(window: str, actions: asyncio.Queue) -> None:
    """The stream that sent from `actions` closed. Nothing changes when the window has connected again since."""
    row = _rows.get(window)
    if row is not None and row.actions is actions:
        row.actions, row.unconnected_since = None, time.monotonic()


def remove(window: str) -> None:
    """The window closed: end its stream and forget it."""
    row = _rows.pop(window, None)
    if row is not None and row.actions is not None:
        row.actions.put_nowait(END)


def end_streams() -> None:
    """End every connected window's stream (the backend is stopping)."""
    for row in _rows.values():
        if row.actions is not None:
            row.actions.put_nowait(END)


def connected_place(window: str) -> Place | None:
    """The place of a window that is connected now, None for any other."""
    row = _rows.get(window)
    return row.place if row is not None and row.actions is not None else None


def speak(tab: str, window: str | None) -> None:
    """The operator's message to `tab` came from `window`; None: it came from somewhere else, so the tab has none."""
    if window is None:
        _window_of_tab.pop(tab, None)
        return
    _window_of_tab[tab] = window
    _row(window).last_tab = tab


def forget_tab(tab: str) -> None:
    """The tab starts a new conversation, which has no window."""
    _window_of_tab.pop(tab, None)


def spoken_window(tab: str) -> SpokenWindow:
    """The window `tab` reaches now. Raises `NoWindow`."""
    window = _window_of_tab.get(tab)
    if window is None:
        raise NoWindow(NOT_FROM_VSCODE)
    _drop_old_rows()
    row = _rows.get(window)
    if row is None or row.actions is None:
        raise NoWindow(WINDOW_GONE)
    if row.last_tab != tab:
        raise NoWindow(NOT_FROM_VSCODE)
    return SpokenWindow(window, row.place, row.placed_at)


def send_action(tab: str, action: dict) -> None:
    """Hand `action` to the window `tab` reaches. Raises `NoWindow`."""
    window = spoken_window(tab).window
    _rows[window].actions.put_nowait(action)


def _row(window: str) -> _Row:
    _drop_old_rows()
    row = _rows.get(window)
    if row is None:
        row = _rows[window] = _Row(unconnected_since=time.monotonic())
    return row


def _drop_old_rows() -> None:
    oldest_kept = time.monotonic() - KEEP_UNCONNECTED_SEC
    for window in [w for w, row in _rows.items() if row.actions is None and row.unconnected_since < oldest_kept]:
        del _rows[window]
