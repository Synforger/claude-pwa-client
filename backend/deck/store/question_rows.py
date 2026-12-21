"""Rows of `questions` as `Question` values: the questions put to the operator on the rows, each kept with its answer. A row is asked again and again, so
a row has a history of them, and the last is the one the row shows in its own question fields (`item.py`). `store/item_rows.py` reads the last question
into each row it gives and calls `save_item_question` when it writes a row, so a question written through a row lands here and the row's own table keeps
those columns empty. Reads and writes the table only. Used by `store/item_rows.py`, `doors/question_history.py` and the step that made the table
(`store/migration_steps/step_021_questions.py`).
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any, Iterable

from backend.deck.item import Item
from backend.deck.question import Question
from backend.deck.rules.question_of_item import holds_question, question_of
from backend.deck.rules.required_fields import is_blank

_COLUMNS = ("id", "item_id", "title", "since_last", "now_state", "outcomes", "candidates", "recommendation", "conclusion", "question_due",
            "needs_human", "asked_by", "asked_at", "answer", "answered_by", "answered_at")
_SELECT = ", ".join(f"q.{name}" for name in _COLUMNS)
_WRITTEN = [name for name in _COLUMNS if name != "id"]
# How many row numbers one statement names (SQLite's limit on variables is far above it).
_NAMED_AT_ONCE = 500


def to_question(row: sqlite3.Row) -> Question:
    values: dict[str, Any] = {name: row[name] for name in _COLUMNS}
    values["outcomes"] = tuple(json.loads(values["outcomes"]))
    values["candidates"] = tuple(json.loads(values["candidates"]))
    values["needs_human"] = bool(values["needs_human"])
    return Question(**values)


def _parameters(question: Question) -> dict[str, Any]:
    values: dict[str, Any] = {name: getattr(question, name) for name in _COLUMNS}
    values["outcomes"] = json.dumps(list(question.outcomes), ensure_ascii=False)
    values["candidates"] = json.dumps(list(question.candidates), ensure_ascii=False)
    values["needs_human"] = int(question.needs_human)
    return values


def last_of(connection: sqlite3.Connection, item_id: int) -> Question | None:
    """The last question put on the row `item_id`; None when none was."""
    row = connection.execute(f"SELECT {_SELECT} FROM questions AS q WHERE q.item_id = ? ORDER BY q.id DESC LIMIT 1", (item_id,)).fetchone()
    return to_question(row) if row is not None else None


def last_by_item(connection: sqlite3.Connection, item_ids: Iterable[int] | None = None) -> dict[int, Question]:
    """The last question of each row, by the row's number: of every row for `None`, else of the rows named."""
    if item_ids is None:
        rows = connection.execute(
            f"SELECT {_SELECT} FROM questions AS q WHERE q.id IN (SELECT MAX(id) FROM questions GROUP BY item_id)").fetchall()
        return {question.item_id: question for question in map(to_question, rows)}
    wanted = list(item_ids)
    found: dict[int, Question] = {}
    for start in range(0, len(wanted), _NAMED_AT_ONCE):
        part = wanted[start:start + _NAMED_AT_ONCE]
        marks = ", ".join("?" for _ in part)
        rows = connection.execute(
            f"SELECT {_SELECT} FROM questions AS q WHERE q.id IN (SELECT MAX(id) FROM questions WHERE item_id IN ({marks}) GROUP BY item_id)", part).fetchall()
        found.update({question.item_id: question for question in map(to_question, rows)})
    return found


def history_of(connection: sqlite3.Connection, item_id: int) -> list[Question]:
    """Every question put on the row `item_id`, the newest first; none for a row that was never asked."""
    rows = connection.execute(f"SELECT {_SELECT} FROM questions AS q WHERE q.item_id = ? ORDER BY q.id DESC", (item_id,))
    return [to_question(row) for row in rows]


def unanswered(connection: sqlite3.Connection) -> list[Question]:
    """The questions that wait for an answer in every row, by the row's number: the last question of a row that has none yet."""
    return [question for _, question in sorted(last_by_item(connection).items()) if is_blank(question.answer)]


def add(connection: sqlite3.Connection, question: Question) -> int:
    """Add a question. → its number."""
    placeholders = ", ".join(f":{name}" for name in _WRITTEN)
    cursor = connection.execute(f"INSERT INTO questions ({', '.join(_WRITTEN)}) VALUES ({placeholders})", _parameters(question))
    return int(cursor.lastrowid)


def remove(connection: sqlite3.Connection, question_id: int) -> None:
    """Delete one question (Deck takes back a question it put that no longer holds)."""
    connection.execute("DELETE FROM questions WHERE id = ?", (question_id,))


def save_item_question(connection: sqlite3.Connection, item: Item, *, answered_by: str | None = None) -> None:
    """Keep what the question fields of the row `item` hold as its last question: written over it, added as a new one when the row asks again after an
    answer, and removed when the fields are empty (the row's question was taken away). `answered_by` is who wrote an answer that this write brings."""
    item_id = item.id or 0
    last = last_of(connection, item_id)
    if not holds_question(item):
        if last is not None:
            connection.execute("DELETE FROM questions WHERE id = ?", (last.id,))
        return
    question = question_of(item, last)
    previous_answer = last.answer if question.id is not None and last is not None else None
    if not is_blank(question.answer) and question.answer != previous_answer:
        question = question.with_changes(answered_by=answered_by)
    if question.id is None:
        add(connection, question)
    else:
        assignments = ", ".join(f"{name} = :{name}" for name in _WRITTEN)
        connection.execute(f"UPDATE questions SET {assignments} WHERE id = :id", _parameters(question))

