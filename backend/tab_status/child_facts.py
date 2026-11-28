"""Reads what the counts of a tab's children need: when each child's conversation last did anything, and the tokens its
conversations took. A child's conversations are those the client keeps for the tab (the current one, or the one a
sleeping child reopens, and the ended ones of its history, `jsonl/chain.py`), each with the records of its sub-agents.

Blocking (files); callers on the event loop run it in a thread. Used by `routes/tab_status.py`.
"""
from __future__ import annotations

import logging
from pathlib import Path

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend._common.state import SessionDef
from backend.jsonl import chain
from backend.sleep.sleep_sensors import last_activity, record_facts_of
from backend.tab_status.record_tokens import answer_tokens
from backend.tab_status.status_view import ChildFacts

logger = logging.getLogger(__name__)


def read_child_facts(children: list[SessionDef]) -> list[ChildFacts]:
    """One entry per child, in the order given."""
    return [_facts_of(child) for child in children]


def _facts_of(child: SessionDef) -> ChildFacts:
    current = Path(child.sleep.record) if child.sleep is not None else jsonl_watcher.get_jsonl_for(child.id)
    records = [segment.path for segment in chain.segments(child.id, current) if segment.path.is_file()]
    if not records:
        return ChildFacts(last_activity=None, tokens=None)
    newest = records[-1]
    try:
        activity = last_activity(newest, record_facts_of(newest))
        answers: dict[str, int] = {}
        for record in records:
            for path in (record, *record.with_suffix("").joinpath("subagents").rglob("*.jsonl")):
                answers.update(answer_tokens(path))
    except OSError:
        logger.info("tab status: a record of child session=%s could not be read", child.id, exc_info=True)
        return ChildFacts(last_activity=None, tokens=None)
    return ChildFacts(last_activity=activity, tokens=sum(answers.values()))
