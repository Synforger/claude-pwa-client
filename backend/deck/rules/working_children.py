"""How many child tabs are working on a subtask now: the conversations that took it up (the `started` lines of its record) and that
are a child tab at work at this moment. A subtask is held by a tier, never by a child tab, so this count is all that shows the
children. Pure: whether a conversation is a working child tab is given by the caller. Used by `service/read_service.py`.
"""
from __future__ import annotations

from typing import Callable, Iterable, Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.vocabulary import CLOSED_STATES, EventKind, Level


def working_children(items: Sequence[Item], events: Iterable[Event], is_working_child: Callable[[str], bool]) -> dict[int, int]:
    """For each open subtask with at least one, the number of different conversations that took it up and are working children."""
    open_subtasks = {item.id for item in items if item.level is Level.SUBTASK and item.state not in CLOSED_STATES}
    sessions: dict[int, set[str]] = {}
    for event in events:
        session_id = event.payload.get("session_id")
        if event.kind is EventKind.STARTED and event.item_id in open_subtasks and isinstance(session_id, str):
            sessions.setdefault(event.item_id, set()).add(session_id)
    counts = {item_id: sum(1 for session_id in ids if is_working_child(session_id)) for item_id, ids in sessions.items()}
    return {item_id: count for item_id, count in counts.items() if count > 0}
