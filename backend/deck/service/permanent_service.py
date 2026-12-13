"""The standing rows every tab has: the goal for the daily errands, the tab's project "daily errands (<tab
name>)" and, under it, the task "waiting on a decision". They are made when missing and found again by key. The goal is made
`provisional` (a tab never confirms a goal, so the operator confirms it once, from the proposals of the operator's turn); a goal already made, in any
state, is left as it is. A decision that has no parent goes under the tab's waiting task. Called by the HTTP and command mouths.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from backend.deck.item import Item
from backend.deck.rules import permanent_names as names
from backend.deck.service.item_insert import checked_insert, insert_with_record
from backend.deck.store import item_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import Level, State
from backend.deck.writer import Writer


@dataclass(frozen=True, slots=True)
class StandingRows:
    goal_id: int
    project_id: int
    waiting_task_id: int


def ensure_standing_rows(database: DeckDatabase, writer: Writer, *, tab_name: str, tier_id: str, at: str | None = None) -> StandingRows:
    """The standing rows of the tab `tab_name` (whose tier id is `tier_id`), made where they are missing."""
    now = database.stamp(at)
    with database.transaction() as connection:
        return _ensure(connection, now, writer, tab_name, tier_id)


def add_decision_without_parent(database: DeckDatabase, writer: Writer, *, tab_name: str, tier_id: str, item: Item,
                                at: str | None = None) -> Item:
    """Put a decision that has no task of its own under the tab's waiting task. `item` is made a subtask of it, held by the
    operator unless it names another assignee; it must hold what such a row needs (a due date, a recommendation,
    candidates). Raises `Refused` when it does not."""
    now = database.stamp(at)
    with database.transaction() as connection:
        standing = _ensure(connection, now, writer, tab_name, tier_id)
        subtask = item.with_changes(level=Level.SUBTASK, parent_id=standing.waiting_task_id,
                                    assignee=item.assignee or "operator")
        return checked_insert(connection, now, writer, subtask)


def _ensure(connection: sqlite3.Connection, now: str, writer: Writer, tab_name: str, tier_id: str) -> StandingRows:
    goal = _find_or_make(connection, now, writer, Item(
        level=Level.GOAL, title=names.DAILY_GOAL_TITLE, done_condition=names.GOAL_ACHIEVED_STATE, state=State.PROVISIONAL,
        permanent_key=names.DAILY_GOAL_KEY))
    project = _find_or_make(connection, now, writer, Item(
        level=Level.PROJECT, parent_id=goal.id, title=names.tab_project_title(tab_name), owner=tier_id,
        deliverable=names.tab_project_deliverable(tab_name), done_condition=names.STANDING_DONE_CONDITION,
        purpose=names.STANDING_PURPOSE, permanent_key=names.tab_project_key(tab_name)))
    task = _find_or_make(connection, now, writer, Item(
        level=Level.TASK, parent_id=project.id, title=names.WAITING_TASK_TITLE, assignee=tier_id,
        done_condition=names.STANDING_DONE_CONDITION, state=State.DOING, permanent_key=names.waiting_task_key(tab_name)))
    return StandingRows(goal.id or 0, project.id or 0, task.id or 0)


def _find_or_make(connection: sqlite3.Connection, now: str, writer: Writer, item: Item) -> Item:
    found = item_rows.find_by_permanent_key(connection, item.permanent_key or "")
    if found is not None:
        return found
    return checked_insert(connection, now, writer, item, standing=True)
