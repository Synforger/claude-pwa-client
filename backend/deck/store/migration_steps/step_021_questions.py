"""Step 21 of the tables: the table `questions`, one row for each question put to the operator on a row, and the move of the questions the rows hold now into
it. The question fields of `items` (`recommendation`, `conclusion`, `candidates`, `answer`, `since_last`, `now_state`, `outcomes`, `question_due`) are copied
to a question of the row and then emptied; a row that holds none of them gets no question. A question keeps who asked (`counterpart_tab`) and the title
(the row's `wait_condition`, else its title); when it was asked and who answered when, are read from the record of the row (`events`): the last line
that wrote a question's words before the answer, and the last line that wrote the answer. A row the record does not tell keeps the row's own times (`created_at` for the
asking, `updated_at` for an answer) and no answerer. The step cannot be undone, so a file with steps behind it is copied first (`store/before_step_copy.py`),
and the step stops, writing nothing, when the questions made are not as many as the rows that held one. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from backend.deck.store.migrations import Migration, MigrationInputs, MigrationStopped

STEP_NUMBER = 21
_MADE = """
CREATE TABLE questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES items(id),
    title TEXT NOT NULL DEFAULT '',
    since_last TEXT,
    now_state TEXT,
    outcomes TEXT NOT NULL DEFAULT '[]',
    candidates TEXT NOT NULL DEFAULT '[]',
    recommendation TEXT,
    conclusion TEXT,
    question_due TEXT,
    needs_human INTEGER NOT NULL DEFAULT 0,
    asked_by TEXT,
    asked_at TEXT NOT NULL DEFAULT '',
    answer TEXT,
    answered_by TEXT,
    answered_at TEXT
)
"""
_INDEX = "CREATE INDEX questions_item ON questions(item_id, id)"
_HOLDING = """
SELECT id, title, wait_condition, counterpart_tab, needs_human, created_at, updated_at,
       recommendation, conclusion, candidates, answer, since_last, now_state, outcomes, question_due
FROM items
WHERE recommendation IS NOT NULL OR conclusion IS NOT NULL OR candidates != '[]' OR answer IS NOT NULL
   OR since_last IS NOT NULL OR now_state IS NOT NULL OR outcomes != '[]' OR question_due IS NOT NULL
ORDER BY id
"""
_EMPTIED = ("UPDATE items SET recommendation = NULL, conclusion = NULL, candidates = '[]', answer = NULL, since_last = NULL, now_state = NULL, "
            "outcomes = '[]', question_due = NULL WHERE id = ?")
_ASKED_BY_THE_RECORD = ("wait_condition", "recommendation", "candidates", "conclusion")


def move_questions(connection: sqlite3.Connection, inputs: MigrationInputs) -> None:
    """Make the table and move into it the questions the rows hold."""
    connection.execute(_MADE)
    connection.execute(_INDEX)
    rows = connection.execute(_HOLDING).fetchall()
    for row in rows:
        _add_question(connection, row)
        connection.execute(_EMPTIED, (row["id"],))
    made = connection.execute("SELECT COUNT(DISTINCT item_id) FROM questions").fetchone()[0]
    left = connection.execute("SELECT COUNT(*) FROM items WHERE recommendation IS NOT NULL OR answer IS NOT NULL OR candidates != '[]'").fetchone()[0]
    if made != len(rows) or left:
        raise MigrationStopped(f"{len(rows)} rows hold a question but {made} questions were made and {left} rows still hold one; nothing was changed")


def _add_question(connection: sqlite3.Connection, row: sqlite3.Row) -> None:
    asked_at, answered_at, answered_by = _times_of_the_record(connection, row)
    connection.execute(
        "INSERT INTO questions (item_id, title, since_last, now_state, outcomes, candidates, recommendation, conclusion, question_due, needs_human, "
        "asked_by, asked_at, answer, answered_by, answered_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (row["id"], (row["wait_condition"] or "").strip() or row["title"], row["since_last"], row["now_state"], row["outcomes"], row["candidates"],
         row["recommendation"], row["conclusion"], row["question_due"], row["needs_human"], row["counterpart_tab"], asked_at, row["answer"],
         answered_by if row["answer"] is not None else None, answered_at if row["answer"] is not None else None))


def _times_of_the_record(connection: sqlite3.Connection, row: sqlite3.Row) -> tuple[str, str | None, str | None]:
    """`(when it was asked, when it was answered, who answered)` of the question the row holds, from the lines of its record."""
    lines = [(line["id"], line["at"], line["writer_id"], line["kind"], _payload(line["payload"]))
             for line in connection.execute("SELECT id, at, writer_id, kind, payload FROM events WHERE item_id = ? ORDER BY id", (row["id"],))]
    answers = [line for line in lines if line[3] == "answered" and (line[4].get("answer") or {}).get("to")]
    last_answer = answers[-1] if answers else None
    before = last_answer[0] if last_answer is not None and row["answer"] is not None else None
    asks = [line for line in lines if line[3] == "fields_changed" and any((line[4].get(name) or {}).get("to") for name in _ASKED_BY_THE_RECORD)
            and (before is None or line[0] < before)]
    asked_at = asks[-1][1] if asks else row["created_at"]
    if row["answer"] is None:
        return asked_at, None, None
    return (asked_at, last_answer[1], last_answer[2]) if last_answer is not None else (asked_at, row["updated_at"], None)


def _payload(text: str) -> dict[str, Any]:
    found = json.loads(text)
    return found if isinstance(found, dict) else {}


STEP = Migration(version=STEP_NUMBER, name="questions", run=move_questions)
