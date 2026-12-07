"""The moves of the operator's pins in the conversation list, as a calculation on the table of pins.

A table of pins maps the key of a list folder (the key the screen gives it, kept as an opaque text) to the ids of the
tabs pinned at the top of that folder, first the top. A tab is pinned in at most one folder. Called by
`list_pins.py`, which keeps the table; nothing here reads or writes a file.
"""
from __future__ import annotations

PIN = "pin"
MOVE_UP = "up"
MOVE_DOWN = "down"
UNPIN = "unpin"
ACTIONS = (PIN, MOVE_UP, MOVE_DOWN, UNPIN)

Pins = dict[str, list[str]]


class NotPinned(ValueError):
    """The tab is not pinned in the folder a move was asked for."""


def pin_of(pins: Pins, session_id: str) -> tuple[str, int] | None:
    """The folder a tab is pinned in and its position there (0 = the top), None when it is not pinned."""
    for folder, session_ids in pins.items():
        if session_id in session_ids:
            return folder, session_ids.index(session_id)
    return None


def without_gone_tabs(pins: Pins, alive: set[str]) -> Pins:
    """The table without the ids that are not in `alive`, and without the folders that hold none."""
    kept = {folder: [sid for sid in session_ids if sid in alive] for folder, session_ids in pins.items()}
    return {folder: session_ids for folder, session_ids in kept.items() if session_ids}


def with_action(pins: Pins, action: str, folder: str, session_id: str, alive: set[str]) -> Pins:
    """The table after `action` on a tab in `folder`. `pin` puts the tab at the top of the folder's pins (taking it
    off the folder it was pinned in); `up` and `down` swap it with its neighbour (a tab at the end stays); `unpin`
    takes it off. Tabs not in `alive` are dropped first, so a closed tab never takes a place a move would stop at.
    Raises `NotPinned` when `up`, `down` or `unpin` names a tab that is not pinned in `folder`."""
    table = without_gone_tabs(pins, alive)
    if action == PIN:
        table = _without(table, session_id)
        table[folder] = [session_id, *table.get(folder, [])]
        return table
    session_ids = table.get(folder, [])
    if session_id not in session_ids:
        raise NotPinned(session_id)
    if action == UNPIN:
        return _without(table, session_id)
    at = session_ids.index(session_id)
    to = at - 1 if action == MOVE_UP else at + 1
    if 0 <= to < len(session_ids):
        moved = list(session_ids)
        moved[at], moved[to] = moved[to], moved[at]
        table[folder] = moved
    return table


def _without(pins: Pins, session_id: str) -> Pins:
    kept = {folder: [sid for sid in session_ids if sid != session_id] for folder, session_ids in pins.items()}
    return {folder: session_ids for folder, session_ids in kept.items() if session_ids}
