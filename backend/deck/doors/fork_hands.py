"""What a tab has on hand besides a question of the operator's: the child tabs at work, the rows its conversation took up and has
not finished, and the other questions of the operator's it holds. Counts them from the client's table of tabs and the book, for
`rules/fork_decision.py`. Blocking (it reads the book); a caller on the event loop runs it in a thread. Used by `doors/fork_door.py`.
"""
from __future__ import annotations

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend._common.state import sessions_meta
from backend.deck.rules.fork_decision import TabHands
from backend.deck.service import read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, EventKind, Level, State
from backend.routes.overview import is_busy


def hands_of(database: DeckDatabase, tab_id: str, item_id: int) -> TabHands:
    """What `tab_id` has on hand besides the row `item_id`."""
    items = read_service.list_items(database)
    conversation = _conversation_of(tab_id)
    took_up = {event.item_id for event in read_service.events_of(database)
               if event.kind is EventKind.STARTED and conversation is not None and event.payload.get("session_id") == conversation}
    errands = sum(1 for item in items if item.id in took_up and item.id != item_id and item.state is State.DOING)
    questions = sum(1 for item in items if _is_question_of(item, tab_id) and item.id != item_id)
    return TabHands(working_children=_working_children_of(tab_id), open_errands=errands, open_questions=questions)


def _conversation_of(tab_id: str) -> str | None:
    """The id of the conversation the tab's claude holds now (the name of its record), None when it has none yet."""
    record = jsonl_watcher.get_jsonl_for(tab_id)
    return record.stem if record is not None else None


def _is_question_of(item, tab_id: str) -> bool:
    return (item.level is Level.SUBTASK and item.assignee == OPERATOR and item.counterpart_tab == tab_id
            and item.state not in CLOSED_STATES)


def _working_children_of(tab_id: str) -> int:
    return sum(1 for meta in list(sessions_meta.values()) if meta.child and meta.parent_id == tab_id and is_busy(meta.id))
