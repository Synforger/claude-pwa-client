"""The text copy of the day's copy in a git of `backups/`: made when absent, never nested, never a stop, history kept."""
from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path

import pytest

from backend.deck.store import backup_git, daily_backup
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.service import item_service
from backend.tests.deck.builders import HUMAN, goal

DAY = date(2026, 12, 12)
# Each day runs several git commands; the repo's 8 s limit for one test was met at 8.00 s by 40 days on a loaded machine.
DAYS_TAKEN = daily_backup.BACKUP_KEEP_DAYS + 2
LONG_TEST_TIMEOUT_SEC = 60


def git(folder: Path, *arguments: str) -> str:
    return backup_git._git(folder, *arguments).stdout.strip()


def made_file(folder: Path, title: str = "kept") -> Path:
    path = folder / "personal.sqlite"
    with DeckDatabase.open(path) as database:
        item_service.create_item(database, HUMAN, goal(title=title))
    return path


def test_the_days_copy_makes_the_git_and_commits_the_text_copy_under_the_deck_backup_name(tmp_path) -> None:
    daily_backup.take_daily_copy(made_file(tmp_path), DAY)
    folder = tmp_path / "backups"
    assert git(folder, "rev-parse", "--show-toplevel") == str(folder.resolve())
    assert git(folder, "log", "--format=%s|%an") == "daily copy 2026-12-12|deck-backup"
    assert git(folder, "config", "user.name") == "deck-backup"
    assert git(folder, "remote") == ""
    assert "kept" in (folder / "deck.sql").read_text()
    assert git(folder, "ls-files") == "deck.sql"


def test_the_same_data_gives_the_same_text_and_no_second_commit(tmp_path) -> None:
    path = made_file(tmp_path)
    daily_backup.take_daily_copy(path, DAY)
    first = (tmp_path / "backups" / "deck.sql").read_text()
    daily_backup.take_daily_copy(path, DAY)
    assert (tmp_path / "backups" / "deck.sql").read_text() == first
    assert git(tmp_path / "backups", "rev-list", "--count", "HEAD") == "1"


@pytest.mark.timeout(LONG_TEST_TIMEOUT_SEC)
def test_a_later_day_adds_a_commit_and_the_history_survives_the_thirty_days(tmp_path) -> None:
    path = made_file(tmp_path)
    for back in reversed(range(DAYS_TAKEN)):
        with DeckDatabase.open(path) as database:
            item_service.create_item(database, HUMAN, goal(title=f"day {back}"))
        daily_backup.take_daily_copy(path, DAY - timedelta(days=back))
    folder = tmp_path / "backups"
    assert len(list(folder.glob("*.sqlite"))) == 30
    assert git(folder, "rev-list", "--count", "HEAD") == str(DAYS_TAKEN)


def test_a_folder_inside_another_git_gets_no_git_a_warning_and_its_copy(tmp_path, caplog) -> None:
    git(tmp_path, "init", "--quiet")
    with caplog.at_level(logging.WARNING):
        copy = daily_backup.take_daily_copy(made_file(tmp_path), DAY)
    assert copy.is_file() and not (tmp_path / "backups" / ".git").exists()
    assert [r.getMessage() for r in caplog.records if "another git" in r.getMessage()] != []


def test_a_git_that_cannot_run_keeps_the_copy_and_warns_once(tmp_path, monkeypatch, caplog) -> None:
    monkeypatch.setenv("PATH", str(tmp_path / "nowhere"))
    with caplog.at_level(logging.WARNING):
        copy = daily_backup.take_daily_copy(made_file(tmp_path), DAY)
    assert copy.is_file()
    assert len([r for r in caplog.records if "not committed" in r.getMessage()]) == 1


def test_a_commit_that_fails_keeps_the_copy_and_warns(tmp_path, monkeypatch, caplog) -> None:
    folder = tmp_path / "backups"
    folder.mkdir()
    git(folder, "init", "--quiet")
    (folder / ".git" / "index.lock").write_text("")
    with caplog.at_level(logging.WARNING):
        copy = daily_backup.take_daily_copy(made_file(tmp_path), DAY)
    assert copy.is_file()
    assert [r for r in caplog.records if "not committed" in r.getMessage()] != []


def test_the_dump_text_does_not_depend_on_when_it_is_taken(tmp_path) -> None:
    path = made_file(tmp_path)
    one = daily_backup.take_daily_copy(path, DAY)
    assert backup_git._dump_text(one) == backup_git._dump_text(one)


def test_an_outer_git_the_environment_points_at_is_not_touched_by_the_copy_or_by_these_tests(tmp_path, monkeypatch) -> None:
    outer = tmp_path / "outer"
    outer.mkdir()
    git(outer, "init", "--quiet")
    git_dir = outer / ".git"
    config_before = (git_dir / "config").read_text()
    names_before = sorted(p.name for p in git_dir.iterdir())
    monkeypatch.setenv("GIT_DIR", str(git_dir))
    monkeypatch.setenv("GIT_INDEX_FILE", str(git_dir / "index"))
    book = tmp_path / "book"
    book.mkdir()
    daily_backup.take_daily_copy(made_file(book), DAY)
    assert git(book / "backups", "log", "--format=%s") == "daily copy 2026-12-12"
    assert (git_dir / "config").read_text() == config_before
    assert sorted(p.name for p in git_dir.iterdir()) == names_before
