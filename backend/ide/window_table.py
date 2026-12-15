"""The VS Code windows the backend knows, and the window each tab was last spoken to from. Written by the doors of the
editor extension (`routes/ide.py`) and by the operator's send doors (`terminal/routes.py`); read by `tabs ide`'s doors.

A window is alive only while its stream of actions is connected. A row that is not connected is kept for
`KEEP_UNCONNECTED_SEC`, so that an extension that reconnects finds it, and is dropped after that.

A tab reaches a window only while both point at each other: the operator's last message to the tab came from it, and
the last message sent from it went to that tab. That tab is the window's talker; the window is told when it changes.

In memory only: after a restart of the backend the extension connects and reports its place again, and a tab gets its
window back with the next message sent from it.
"""
from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass

from backend.ide import query_table

#: How long a row that is not connected is kept.
KEEP_UNCONNECTED_SEC = 60.0
#: The codes of the two refusals of `spoken_window`.
NOT_FROM_VSCODE = "ide_not_from_vscode"
WINDOW_GONE = "ide_window_gone"
#: What ends a window's stream of actions when it is put in its queue.
END = object()
#: The protocol of the extension this backend speaks. An extension that reports none (or an older one) takes only the
#: three hands of the first version, in their flat frames; every other hand needs this one.
CURRENT_PROTOCOL = 2
#: The action that tells a window the tab it talks to changed. Only this table sends it.
TALKER_CHANGED = {"kind": "talker", "args": {}}
# An id the extension makes (a UUID), loosely: it goes into a URL path and keys the table.
_WINDOW_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")


@dataclass(frozen=True)
class LineRange:
    """Lines of a file, counted from 1, both ends included."""

    start: int
    end: int


@dataclass(frozen=True)
class LastError:
    """The last hand the window could not carry out: its kind and what VS Code said."""

    kind: str
    message: str


@dataclass(frozen=True)
class Place:
    """Where the operator is in a window. `file` is None when the window shows no file (no editor, an untitled one, a
    diff). `preview` is True when `file` is the source of a Markdown preview in front, not an editor of its own (then
    there are no lines). `protocol` is the protocol of the extension that reports it, None for the first version,
    which did not say."""

    name: str
    folder: str
    file: str | None
    selection: LineRange | None
    visible: LineRange | None
    protocol: int | None = None
    last_error: LastError | None = None
    preview: bool = False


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


class ExtensionOld(Exception):
    """The window's extension is of an older protocol than the hand needs."""


@dataclass(frozen=True)
class QueryFrame:
    """A query put in a window's queue."""

    id: str
    kind: str
    args: dict


@dataclass(frozen=True)
class QueryCancel:
    """The tab stopped waiting for the query `id`: the window may drop what it began for it."""

    id: str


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
        query_table.end_window(window)


def remove(window: str) -> None:
    """The window closed: end its stream and forget it."""
    row = _rows.pop(window, None)
    if row is not None and row.actions is not None:
        row.actions.put_nowait(END)
    query_table.end_window(window)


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
    before = _talkers(_window_of_tab.get(tab), window)
    if window is None:
        _window_of_tab.pop(tab, None)
    else:
        _window_of_tab[tab] = window
        _row(window).last_tab = tab
    _tell_changed_talkers(before)


def forget_tab(tab: str) -> None:
    """The tab starts a new conversation, which has no window."""
    before = _talkers(_window_of_tab.get(tab))
    _window_of_tab.pop(tab, None)
    _tell_changed_talkers(before)


def talking_tab(window: str) -> str | None:
    """The tab `window` talks to: the window's last tab, while that tab's window is this one and this one is connected.
    None when there is none. Every door that reaches from a tab to a window, and the one that names the tab, decide by
    this."""
    row = _rows.get(window)
    if row is None or row.actions is None or row.last_tab is None or _window_of_tab.get(row.last_tab) != window:
        return None
    return row.last_tab


def spoken_window(tab: str) -> SpokenWindow:
    """The window `tab` reaches now. Raises `NoWindow`."""
    window = _window_of_tab.get(tab)
    if window is None:
        raise NoWindow(NOT_FROM_VSCODE)
    _drop_old_rows()
    row = _rows.get(window)
    if talking_tab(window) == tab:
        return SpokenWindow(window, row.place, row.placed_at)
    raise NoWindow(WINDOW_GONE if row is None or row.actions is None else NOT_FROM_VSCODE)


def protocol_of(window: str) -> int:
    """The protocol of the extension of `window`: 1 for the first version, which reported none."""
    row = _rows.get(window)
    return row.place.protocol or 1 if row is not None and row.place is not None else 1


def send_action(tab: str, action: dict) -> None:
    """Hand `action` (the frame of the hand without its `type`) to the window `tab` reaches. Raises `NoWindow`."""
    _rows[spoken_window(tab).window].actions.put_nowait(action)


def send_query(tab: str, query: QueryFrame) -> None:
    """Hand `query` to the window `tab` reaches. Raises `NoWindow`."""
    _rows[spoken_window(tab).window].actions.put_nowait(query)


def cancel_query(window: str, query_id: str) -> None:
    """Tell `window`, when it is connected, that the tab no longer waits for the query `query_id`."""
    row = _rows.get(window)
    if row is not None and row.actions is not None:
        row.actions.put_nowait(QueryCancel(query_id))


def _talkers(*windows: str | None) -> dict[str, str | None]:
    return {window: talking_tab(window) for window in windows if window is not None}


def _tell_changed_talkers(before: dict[str, str | None]) -> None:
    for window, was in before.items():
        row = _rows.get(window)
        if talking_tab(window) != was and row is not None and row.actions is not None:
            row.actions.put_nowait(dict(TALKER_CHANGED))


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
