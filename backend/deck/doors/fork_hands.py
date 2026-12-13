"""What a tab has on hand besides a question of the operator's: the child tabs at work, the rows its conversation took up and has
not finished, and the other questions of the operator's it holds, and how old the prompt cache of its conversation is. Counts them
from the client's table of tabs, the book and the record, for `rules/fork_decision.py`. Blocking (it reads the book and the
record); a caller on the event loop runs it in a thread. Used by `doors/fork_door.py` and `doors/talk_fork_door.py`.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend._common.state import sessions_meta
from backend.cache_warm.warm_sensors import read_record
from backend.cache_warm.warm_settings import CACHE_LIFETIME_MINUTES
from backend.deck.item import Item
from backend.deck.rules.fork_decision import TabHands, cache_is_warm
from backend.deck.service import read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, EventKind, Level, State
from backend.routes.overview import is_busy


def hands_of(database: DeckDatabase, tab_id: str, item_id: int) -> TabHands:
    """What `tab_id` has on hand besides the row `item_id`."""
    questions = sum(1 for item in read_service.list_items(database) if _is_question_of(item, tab_id) and item.id != item_id)
    return TabHands(working_children=_working_children_of(tab_id), open_errands=len(errands_of(database, tab_id, item_id)),
                    open_questions=questions, cache_is_warm=cache_of(tab_id).is_warm)


def errands_of(database: DeckDatabase, tab_id: str, except_item: int | None = None) -> list[Item]:
    """The rows the tab's conversation took up and has not finished (doing), the one it took up last first."""
    conversation = _conversation_of(tab_id)
    if conversation is None:
        return []
    started = [event for event in read_service.events_of(database)
               if event.kind is EventKind.STARTED and event.payload.get("session_id") == conversation]
    order = {event.item_id: index for index, event in enumerate(started)}
    items = [item for item in read_service.list_items(database)
             if item.id in order and item.id != except_item and item.state is State.DOING]
    return sorted(items, key=lambda item: order[item.id], reverse=True)


def cache_of(tab_id: str) -> "CacheAge":
    """How old the prompt cache of the tab's conversation is: the time since its last answer (None when it has none)."""
    meta = sessions_meta.get(tab_id)
    answered_at = read_record(meta)[1].last_answer_at if meta is not None else None
    minutes = None if answered_at is None else (time.time() - answered_at) / 60
    return CacheAge(minutes, cache_is_warm(minutes, CACHE_LIFETIME_MINUTES))


@dataclass(frozen=True, slots=True)
class CacheAge:
    """The minutes since the conversation last called the API (None when it never did), and whether its cache is still there."""

    minutes: float | None
    is_warm: bool


def _conversation_of(tab_id: str) -> str | None:
    """The id of the conversation the tab's claude holds now (the name of its record), None when it has none yet."""
    record = jsonl_watcher.get_jsonl_for(tab_id)
    return record.stem if record is not None else None


def _is_question_of(item, tab_id: str) -> bool:
    return (item.level is Level.SUBTASK and item.assignee == OPERATOR and item.counterpart_tab == tab_id
            and item.state not in CLOSED_STATES)


def _working_children_of(tab_id: str) -> int:
    return sum(1 for meta in list(sessions_meta.values()) if meta.child and meta.parent_id == tab_id and is_busy(meta.id))
