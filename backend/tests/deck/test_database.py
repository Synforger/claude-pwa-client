"""A Deck file: its tables, the steps that make and bring them up to date, the record that is only added to, and the one
transaction a write is."""
from __future__ import annotations

import sqlite3

import pytest

from backend.deck.service import item_service
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.store.migrations import Migration, UnsupportedVersion, current_version
from backend.tests.deck.builders import HUMAN, build_tree, goal, tab

EXTRA = Migration(len(MIGRATIONS) + 1, "extra", "CREATE TABLE extra_notes (id INTEGER PRIMARY KEY, note TEXT);")


def tables(database: DeckDatabase) -> set[str]:
    with database.reading() as connection:
        return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def test_a_new_file_is_made_with_the_tables_of_every_step_in_order(tmp_path) -> None:
    with DeckDatabase.open(tmp_path / "deck" / "personal.sqlite") as database:
        assert {"items", "links", "labels", "item_labels", "events", "schema_version"} <= tables(database)
        assert {"calendar_entries", "calendar_syncs", "calendar_book_sync"} <= tables(database)
        with database.reading() as connection:
            steps = [tuple(row) for row in connection.execute("SELECT version, name FROM schema_version ORDER BY version")]
            assert steps[:5] == [(1, "core"), (2, "pending_notices"), (3, "calendar"), (4, "request_text"), (5, "next_step")]


def test_the_file_is_made_in_a_folder_that_is_made_too(tmp_path) -> None:
    DeckDatabase.open(tmp_path / "a" / "b" / "deck.sqlite").close()
    assert (tmp_path / "a" / "b" / "deck.sqlite").is_file()


def test_opening_a_file_again_takes_no_step_twice(tmp_path) -> None:
    path = tmp_path / "deck.sqlite"
    DeckDatabase.open(path).close()
    with DeckDatabase.open(path) as database, database.reading() as connection:
        assert current_version(connection) == len(MIGRATIONS)
        assert connection.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0] == len(MIGRATIONS)


def test_a_later_piece_adds_its_step_and_a_file_made_before_takes_only_that_step(tmp_path) -> None:
    path = tmp_path / "deck.sqlite"
    with DeckDatabase.open(path) as first:
        item_service.create_item(first, HUMAN, goal())
    with DeckDatabase.open(path, migrations_to_take=(*MIGRATIONS, EXTRA)) as second:
        assert "extra_notes" in tables(second)
        with second.reading() as connection:
            assert [row[0] for row in connection.execute("SELECT version FROM schema_version ORDER BY version")] == list(range(1, len(MIGRATIONS) + 2))
            assert connection.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 1


def test_the_step_that_adds_what_a_calendar_holds_of_an_event_keeps_the_entries_of_a_file_made_before_it_and_clears_the_sync_tokens(tmp_path) -> None:
    path = tmp_path / "deck.sqlite"
    before_step = [step for step in MIGRATIONS if step.version < 11]
    assert [step.name for step in MIGRATIONS][10] == "calendar_body"
    with DeckDatabase.open(path, migrations_to_take=tuple(before_step)) as old:
        with old.transaction() as connection:
            connection.execute("INSERT INTO calendar_entries (calendar_id, entry_id, title, starts_at, ends_at, all_day, deck_only, span_start, "
                               "span_end, created_at, updated_at) VALUES ('work', 'e1', 'review', '2026-12-15T10:00:00+09:00', "
                               "'2026-12-15T11:00:00+09:00', 0, 0, 1, 2, 'then', 'then')")
            connection.execute("INSERT INTO calendar_syncs (calendar_id, color, sync_token) VALUES ('work', '#9fe1e7', 'token-before')")
        with old.reading() as connection:
            assert "location" not in [row[1] for row in connection.execute("PRAGMA table_info(calendar_entries)")]
    with DeckDatabase.open(path) as new, new.reading() as connection:
        assert [row[1] for row in connection.execute("PRAGMA table_info(calendar_entries)")][-8:] == [
            "location", "description", "guests", "html_link", "organizer_name", "organizer_email", "meeting_url", "attachments"]
        assert [row[1] for row in connection.execute("PRAGMA table_info(calendar_syncs)")][-1] == "name"
        assert [tuple(row) for row in connection.execute("SELECT entry_id, title, location, description, guests, html_link FROM calendar_entries")] == [
            ("e1", "review", None, None, None, None)]
        assert connection.execute("SELECT color, name, sync_token FROM calendar_syncs").fetchone()[:] == ("#9fe1e7", None, None)
        assert connection.execute("SELECT name FROM schema_version WHERE version = 11").fetchone()[0] == "calendar_body"


def test_the_step_that_adds_the_path_of_a_row_s_folder_keeps_the_rows_of_a_file_made_before_it_with_none(tmp_path) -> None:
    path = tmp_path / "deck.sqlite"
    before_step = [step for step in MIGRATIONS if step.version < 12]
    assert [step.name for step in MIGRATIONS][11] == "work_path"
    with DeckDatabase.open(path, migrations_to_take=tuple(before_step)) as old:
        with old.transaction() as connection:
            connection.execute("INSERT INTO items (level, title, state, position, created_at, updated_at) VALUES ('task', 'kept', 'todo', 0, 'then', 'then')")
        with old.reading() as connection:
            assert "work_path" not in [row[1] for row in connection.execute("PRAGMA table_info(items)")]
    with DeckDatabase.open(path) as new, new.reading() as connection:
        assert [tuple(row) for row in connection.execute("SELECT title, work_path FROM items")] == [("kept", None)]
        assert connection.execute("SELECT name FROM schema_version WHERE version = 12").fetchone()[0] == "work_path"


def test_the_step_that_adds_the_day_a_question_is_due_keeps_the_rows_of_a_file_made_before_it_with_none(tmp_path) -> None:
    path = tmp_path / "deck.sqlite"
    (question_step,) = [step for step in MIGRATIONS if step.name == "question_due"]
    with DeckDatabase.open(path, migrations_to_take=tuple(step for step in MIGRATIONS if step.version < question_step.version)) as old:
        with old.transaction() as connection:
            connection.execute("INSERT INTO items (level, title, state, position, created_at, updated_at) VALUES ('task', 'kept', 'todo', 0, 'then', 'then')")
        with old.reading() as connection:
            assert "question_due" not in [row[1] for row in connection.execute("PRAGMA table_info(items)")]
    with DeckDatabase.open(path) as new, new.reading() as connection:
        assert [tuple(row) for row in connection.execute("SELECT title, question_due FROM items")] == [("kept", None)]
        assert connection.execute("SELECT name FROM schema_version WHERE version = ?", (question_step.version,)).fetchone()[0] == "question_due"


def test_a_file_made_by_a_newer_deck_is_refused_and_left_alone(tmp_path) -> None:
    path = tmp_path / "deck.sqlite"
    DeckDatabase.open(path, migrations_to_take=(*MIGRATIONS, EXTRA)).close()
    with pytest.raises(UnsupportedVersion):
        DeckDatabase.open(path)
    with DeckDatabase.open(path, migrations_to_take=(*MIGRATIONS, EXTRA)) as again:
        assert "extra_notes" in tables(again)


def test_steps_that_skip_or_repeat_a_number_are_refused() -> None:
    with pytest.raises(ValueError):
        DeckDatabase.open(MEMORY_PATH, migrations_to_take=(MIGRATIONS[0], Migration(3, "gap", "SELECT 1;")))
    with pytest.raises(ValueError):
        DeckDatabase.open(MEMORY_PATH, migrations_to_take=(MIGRATIONS[0], Migration(1, "again", "SELECT 1;")))


def test_a_step_that_fails_leaves_nothing_of_itself_and_the_version_before(tmp_path) -> None:
    path = tmp_path / "deck.sqlite"
    DeckDatabase.open(path).close()
    broken = Migration(len(MIGRATIONS) + 1, "broken", "CREATE TABLE half_made (id INTEGER); THIS IS NOT SQL;")
    with pytest.raises(sqlite3.Error):
        DeckDatabase.open(path, migrations_to_take=(*MIGRATIONS, broken))
    with DeckDatabase.open(path) as database:
        assert "half_made" not in tables(database)
        with database.reading() as connection:
            assert current_version(connection) == len(MIGRATIONS)


def test_a_line_of_the_record_is_never_changed_or_removed(database: DeckDatabase) -> None:
    build_tree(database)
    with database.transaction() as connection:
        with pytest.raises(sqlite3.IntegrityError, match="only added"):
            connection.execute("UPDATE events SET kind = 'x'")
        with pytest.raises(sqlite3.IntegrityError, match="only added"):
            connection.execute("DELETE FROM events")


def test_a_line_names_a_row_that_is_there(database: DeckDatabase) -> None:
    with database.transaction() as connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO events (item_id, at, writer_kind, writer_id, kind) VALUES (99, 'x', 'human', 'a', 'created')")


def test_a_line_between_rows_names_one_other_row_or_one_other_file_and_not_both_or_neither(database: DeckDatabase) -> None:
    ids = build_tree(database)
    with database.transaction() as connection:
        for other, external in ((None, None), (ids["goal"], "shared")):
            with pytest.raises(sqlite3.IntegrityError):
                connection.execute("INSERT INTO links (kind, item_id, other_id, external_db, created_at) VALUES ('depends', ?, ?, ?, 'x')",
                                   (ids["task"], other, external))


def test_one_source_key_names_one_row_in_a_file(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = "INSERT INTO items (level, parent_id, title, state, created_at, updated_at, source_name, source_id) VALUES ('task', ?, 't', 'todo', 'x', 'x', 'list', '1')"
    with database.transaction() as connection:
        connection.execute(row, (ids["project"],))
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(row, (ids["project"],))


def test_a_write_that_raises_leaves_nothing_behind(database: DeckDatabase) -> None:
    with pytest.raises(RuntimeError):
        with database.transaction() as connection:
            connection.execute("INSERT INTO labels (name) VALUES ('kept?')")
            raise RuntimeError("stop")
    with database.reading() as connection:
        assert connection.execute("SELECT COUNT(*) FROM labels").fetchone()[0] == 0
        assert not connection.in_transaction


def test_a_write_takes_its_time_from_the_clock_it_was_opened_with(database: DeckDatabase) -> None:
    # Opening the file stamped its first step (09:01); each write reads the clock once.
    made = item_service.create_item(database, HUMAN, goal())
    assert made.created_at == made.updated_at == "2026-12-01T09:02:00+00:00"
    assert item_service.create_item(database, HUMAN, goal()).created_at == "2026-12-01T09:03:00+00:00"
