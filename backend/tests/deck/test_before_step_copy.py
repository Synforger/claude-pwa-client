"""The copy of a Deck file before it takes steps of the tables: made once, as the file was before the step, in the folder of the days' copies;
not made for a new file or one that has nothing more to take; the step not taken (the file left as it was) when the copy cannot be written;
and kept by the clearing of the days' copies, which removes dates only."""
from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from backend.deck.store.daily_backup import BACKUP_FOLDER, remove_old_copies
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.store.migrations import MigrationStopped, current_version
from backend.deck.store.scale import RowScales, Scale

NOW = "2026-12-01T00:00:00+00:00"
BEFORE_STEP = 9
COPY_NAME = "deck.sqlite.before-step-10.sqlite"


class OneToOne:
    """A yardstick where one dollar makes 1% for every holder."""

    def scales_of(self, holder: str | None) -> RowScales:
        scale = Scale("personal", 1.0)
        return RowScales(scale, scale)


def file_at_step_9(tmp_path) -> str:
    path = str(tmp_path / "deck.sqlite")
    DeckDatabase.open(path, migrations_to_take=MIGRATIONS[:BEFORE_STEP]).close()
    connection = sqlite3.connect(path)
    connection.execute("INSERT INTO items (level, title, state, estimate_head_usd, created_at, updated_at) VALUES ('task', 'row', 'todo', 3.0, ?, ?)", (NOW, NOW))
    connection.commit()
    connection.close()
    return path


def copies_of(tmp_path) -> list[str]:
    folder = tmp_path / BACKUP_FOLDER
    return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []


def test_opening_a_file_that_has_a_step_to_take_makes_one_copy_that_holds_the_file_as_it_was(tmp_path) -> None:
    path = file_at_step_9(tmp_path)
    DeckDatabase.open(path, scale_source=OneToOne).close()
    assert copies_of(tmp_path) == [COPY_NAME]
    copy = sqlite3.connect(tmp_path / BACKUP_FOLDER / COPY_NAME)
    assert current_version(copy) == BEFORE_STEP
    assert copy.execute("SELECT estimate_head_usd FROM items").fetchone() == (3.0,)
    copy.close()
    migrated = sqlite3.connect(path)
    assert current_version(migrated) == len(MIGRATIONS) and migrated.execute("SELECT estimate_head_pct FROM items").fetchone() == (3.0,)
    migrated.close()


def test_opening_again_makes_no_second_copy(tmp_path) -> None:
    path = file_at_step_9(tmp_path)
    DeckDatabase.open(path, scale_source=OneToOne).close()
    DeckDatabase.open(path, scale_source=OneToOne).close()
    assert copies_of(tmp_path) == [COPY_NAME]


def test_a_copy_that_is_there_is_kept_as_it_is_when_a_stopped_step_is_taken_later(tmp_path) -> None:
    path = file_at_step_9(tmp_path)
    with pytest.raises(MigrationStopped):
        DeckDatabase.open(path)  # no yardstick given: the step stops, after the copy was made
    first = (tmp_path / BACKUP_FOLDER / COPY_NAME).stat().st_mtime_ns
    DeckDatabase.open(path, scale_source=OneToOne).close()
    assert copies_of(tmp_path) == [COPY_NAME] and (tmp_path / BACKUP_FOLDER / COPY_NAME).stat().st_mtime_ns == first


def test_a_new_file_and_a_file_with_nothing_more_to_take_are_not_copied(tmp_path) -> None:
    DeckDatabase.open(tmp_path / "new.sqlite").close()
    DeckDatabase.open(tmp_path / "new.sqlite").close()
    DeckDatabase.open(":memory:").close()
    assert copies_of(tmp_path) == []


def test_a_copy_that_cannot_be_written_stops_the_step_and_the_file_stays_as_it_was(tmp_path) -> None:
    path = file_at_step_9(tmp_path)
    (tmp_path / BACKUP_FOLDER).write_text("a file where the folder of the copies should be")
    with pytest.raises(MigrationStopped, match="the copy before step 10 cannot be written"):
        DeckDatabase.open(path, scale_source=OneToOne)
    connection = sqlite3.connect(path)
    assert current_version(connection) == BEFORE_STEP
    assert connection.execute("SELECT estimate_head_usd FROM items").fetchone() == (3.0,)
    connection.close()


def test_the_clearing_of_the_days_copies_leaves_the_copy_before_a_step(tmp_path) -> None:
    path = file_at_step_9(tmp_path)
    DeckDatabase.open(path, scale_source=OneToOne).close()
    folder = tmp_path / BACKUP_FOLDER
    (folder / "2020-01-01.sqlite").write_text("a day long past")
    removed = remove_old_copies(folder, date(2026, 12, 19))
    assert [copy.name for copy in removed] == ["2020-01-01.sqlite"]
    assert copies_of(tmp_path) == [COPY_NAME]
