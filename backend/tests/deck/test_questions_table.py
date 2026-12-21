"""The questions put to the operator are kept in the table `questions`, one row each time a row asks: `ask` writes a question and the answer fills it, asking again
after an answer adds a question and leaves the answered one, the row shows its last question in its own fields while its own table keeps those columns empty, your
turn reads the questions that wait, and the step that made the table moves the questions the rows held, with the times and the answerer the record told, and
leaves a copy of the file as it was."""
from __future__ import annotations

import json
import sqlite3

from backend.deck.doors.question_history import question_json, read_history, read_unanswered
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.service import item_service, question_service, read_service
from backend.deck.store.before_step_copy import copy_path
from backend.deck.store.daily_backup import BACKUP_FOLDER
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.store.migrations import current_version
from backend.tests.deck.builders import HUMAN, asked_form, build_tree, operator_subtask, tab

ALPHA = tab("alpha", "tab-alpha")
ASK = dict(question="Which colour?", recommendation="A", candidates=["A", "B"], due="2026-12-31")
QUESTION_STEP = 21
EMPTY_COLUMNS = "recommendation IS NULL AND conclusion IS NULL AND candidates = '[]' AND answer IS NULL AND since_last IS NULL AND now_state IS NULL AND outcomes = '[]' AND question_due IS NULL"


def ask(database: DeckDatabase, task_id: int, **more) -> None:
    question_service.ask_item(database, more.pop("writer", ALPHA), task_id, **{**ASK, **asked_form(ASK["candidates"]), **more})


def rows_of(database: DeckDatabase, sql: str, *parameters) -> list[sqlite3.Row]:
    with database.reading() as connection:
        return connection.execute(sql, parameters).fetchall()


def test_asking_writes_a_question_and_leaves_the_columns_of_the_row_empty(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"], needs_human=True)
    (question,) = read_history(database, ids["task"])
    assert (question.title, question.recommendation, question.candidates, question.question_due, question.needs_human, question.asked_by) == (
        "Which colour?", "A", ("A", "B"), "2026-12-31", True, "tab-alpha")
    assert question.answer is None and question.asked_at
    assert len(question.outcomes) == 2 and question.since_last and question.now_state and question.conclusion
    assert rows_of(database, f"SELECT COUNT(*) FROM items WHERE id = ? AND {EMPTY_COLUMNS}", ids["task"])[0][0] == 1
    row = read_service.get_item(database, ids["task"])
    assert (row.recommendation, row.candidates, row.question_due, row.answer, row.wait_condition) == ("A", ("A", "B"), "2026-12-31", None, "Which colour?")


def test_the_answer_fills_the_question_with_who_and_when_and_asking_again_adds_one(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    question_service.answer_question(database, HUMAN, ids["task"], "B", at="2026-12-21T10:00:00+09:00")
    (answered,) = read_history(database, ids["task"])
    assert (answered.answer, answered.answered_by, answered.answered_at, answered.question_due) == ("B", "operator", "2026-12-21T01:00:00+00:00", "2026-12-31")
    assert read_service.get_item(database, ids["task"]).question_due is None
    ask(database, ids["task"], question="Which size?", recommendation="L", candidates=["L", "S"], **asked_form(["L", "S"]))
    newest, oldest = read_history(database, ids["task"])
    assert (newest.title, newest.answer, oldest.title, oldest.answer) == ("Which size?", None, "Which colour?", "B")
    row = read_service.get_item(database, ids["task"])
    assert (row.recommendation, row.answer, row.candidates) == ("L", None, ("L", "S"))
    assert [question.title for question in read_unanswered(database)] == ["Which size?"]


def test_a_question_written_again_stays_one_question(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    ask(database, ids["task"], rewrite=True, recommendation="B")
    (question,) = read_history(database, ids["task"])
    assert question.recommendation == "B" and question.answer is None


def test_your_turn_lists_the_question_that_waits_with_the_words_it_was_asked_with(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    shown = read_your_turn([("personal", database)])["open"]
    assert [(entry["item"]["id"], entry["item"]["recommendation"], entry["item"]["candidates"]) for entry in shown] == [(ids["task"], "A", ["A", "B"])]
    question_service.answer_question(database, HUMAN, ids["task"], "A")
    assert read_your_turn([("personal", database)])["open"] == []


def test_the_history_json_has_the_lists_as_lists_and_the_newest_first(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    shown = question_json(read_history(database, ids["task"])[0])
    assert shown["candidates"] == ["A", "B"] and isinstance(shown["outcomes"], list) and shown["answer"] is None
    assert read_history(database, 9999) == []


def test_a_request_made_for_the_operator_keeps_its_question_and_answer_in_the_table(database: DeckDatabase) -> None:
    ids = build_tree(database)
    request = item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"])).id or 0
    (waiting,) = read_history(database, request)
    assert (waiting.recommendation, waiting.candidates, waiting.answer) == ("yes", ("yes", "no"), None)
    item_service.answer_item(database, HUMAN, request, "no")
    (answered,) = read_history(database, request)
    assert (answered.answer, answered.answered_by) == ("no", "operator")
    assert rows_of(database, f"SELECT COUNT(*) FROM items WHERE id = ? AND {EMPTY_COLUMNS}", request)[0][0] == 1


def file_at_step_20(tmp_path, *, steps_taken: int = QUESTION_STEP - 1) -> str:
    """A file as it was before the questions moved (at step 20 unless `steps_taken` says another): a task that waits with a question asked on the 3rd, and a task
    answered on the 5th that was asked on the 4th."""
    path = str(tmp_path / "deck.sqlite")
    DeckDatabase.open(path, migrations_to_take=MIGRATIONS[:steps_taken]).close()
    connection = sqlite3.connect(path)
    insert = ("INSERT INTO items (id, level, title, state, position, created_at, updated_at, waiting_on, wait_condition, counterpart_tab, recommendation, candidates, "
              "conclusion, since_last, now_state, outcomes, question_due, answer) VALUES (?, 'task', ?, ?, 0, '2026-12-01T00:00:00+09:00', '2026-12-05T00:00:00+09:00', "
              "?, ?, 'tab-alpha', ?, ?, 'why', 'since', 'now', ?, ?, ?)")
    connection.execute(insert, (1, "waits", "waiting", "operator", "Which colour?", "A", json.dumps(["A", "B"]), json.dumps(["one", "two"]), "2026-12-31", None))
    connection.execute(insert, (2, "answered", "doing", None, None, "X", json.dumps(["X"]), json.dumps(["it"]), None, "X it is"))
    connection.execute("INSERT INTO items (id, level, title, state, position, created_at, updated_at) VALUES (3, 'task', 'never asked', 'todo', 0, 'then', 'then')")
    events = [(1, "2026-12-03T09:00:00+09:00", "tab-alpha", "fields_changed", {"wait_condition": {"from": None, "to": "Which colour?"}}),
              (2, "2026-12-04T09:00:00+09:00", "tab-alpha", "fields_changed", {"recommendation": {"from": None, "to": "X"}}),
              (2, "2026-12-05T09:00:00+09:00", "operator", "answered", {"answer": {"from": None, "to": "X it is"}})]
    for item_id, at, writer, kind, payload in events:
        connection.execute("INSERT INTO events (item_id, at, writer_kind, writer_id, kind, payload) VALUES (?, ?, 'tab', ?, ?, ?)", (item_id, at, writer, kind, json.dumps(payload)))
    connection.commit()
    connection.close()
    return path


def test_the_step_moves_the_questions_the_rows_hold_and_empties_their_columns(tmp_path) -> None:
    path = file_at_step_20(tmp_path)
    database = DeckDatabase.open(path)
    try:
        assert rows_of(database, "SELECT COUNT(*) FROM items WHERE " + EMPTY_COLUMNS)[0][0] == 3
        waiting, answered = read_history(database, 1)[0], read_history(database, 2)[0]
        assert (waiting.title, waiting.candidates, waiting.outcomes, waiting.question_due, waiting.asked_by, waiting.asked_at, waiting.answer) == (
            "Which colour?", ("A", "B"), ("one", "two"), "2026-12-31", "tab-alpha", "2026-12-03T09:00:00+09:00", None)
        assert (answered.title, answered.answer, answered.answered_by, answered.answered_at, answered.asked_at) == (
            "answered", "X it is", "operator", "2026-12-05T09:00:00+09:00", "2026-12-04T09:00:00+09:00")
        assert read_history(database, 3) == []
        row = read_service.get_item(database, 1)
        assert (row.recommendation, row.candidates, row.question_due, row.since_last) == ("A", ("A", "B"), "2026-12-31", "since")
        assert read_service.get_item(database, 2).answer == "X it is"
    finally:
        database.close()


def test_the_copy_before_the_step_holds_the_questions_in_the_rows_as_they_were(tmp_path) -> None:
    path = file_at_step_20(tmp_path)
    DeckDatabase.open(path).close()
    copy = sqlite3.connect(copy_path(tmp_path / "deck.sqlite", QUESTION_STEP))
    try:
        assert (tmp_path / BACKUP_FOLDER).is_dir() and current_version(copy) == QUESTION_STEP - 1
        assert copy.execute("SELECT recommendation, answer FROM items ORDER BY id").fetchall() == [("A", None), ("X", "X it is"), (None, None)]
    finally:
        copy.close()


def test_a_file_at_step_19_goes_up_to_the_last_step_with_its_questions_moved_the_overview_column_and_the_views_table_made(tmp_path) -> None:
    path = file_at_step_20(tmp_path, steps_taken=19)
    DeckDatabase.open(path).close()
    connection = sqlite3.connect(path)
    try:
        assert current_version(connection) == len(MIGRATIONS) == MIGRATIONS[-1].version
        assert [row[0] for row in connection.execute("SELECT name FROM schema_version WHERE version BETWEEN 20 AND 22 ORDER BY version")] == ["overview", "questions", "views"]
        assert "overview" in {row[1] for row in connection.execute("PRAGMA table_info(items)")}
        assert connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'views'").fetchone() is not None
        assert connection.execute("SELECT item_id, recommendation, answer FROM questions ORDER BY item_id").fetchall() == [(1, "A", None), (2, "X", "X it is")]
        assert connection.execute(f"SELECT COUNT(*) FROM items WHERE {EMPTY_COLUMNS}").fetchone() == (3,)
        assert (tmp_path / BACKUP_FOLDER / "deck.sqlite.before-step-20.sqlite").is_file()
    finally:
        connection.close()


def test_a_new_file_has_the_table_and_no_question(tmp_path) -> None:
    path = str(tmp_path / "deck.sqlite")
    DeckDatabase.open(path).close()
    connection = sqlite3.connect(path)
    assert current_version(connection) == len(MIGRATIONS) and connection.execute("SELECT COUNT(*) FROM questions").fetchone() == (0,)
    connection.close()


def test_the_table_is_read_by_row(tmp_path) -> None:
    path = str(tmp_path / "deck.sqlite")
    DeckDatabase.open(path).close()
    connection = sqlite3.connect(path)
    assert connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = 'questions_item'").fetchone() is not None
    connection.close()
