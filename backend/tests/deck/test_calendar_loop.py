"""The timer that reads the calendars of the books: which books it reads, when, that a book with no key file is skipped and
counted, and that the timer starts with Deck's others and stops when cancelled."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from pathlib import Path

import pytest

from backend._common import config as _config
from backend.deck import calendar_loop, loops
from backend.deck.book_declaration import BookDeclaration
from backend.deck.calendar_loop import BookCalendar, PassReport, read_due_books
from backend.deck.service import calendar_service
from backend.deck.store.deck_database import DeckDatabase
from backend.tests.deck.calendar_builders import (KEY_FILE, MARK, MONDAY_MORNING, WORK, MovingClock, StandInSource, read,
                                                  timed)
from backend.tests.deck.test_book_backup_loops import fake_config, write_declarations


def declaration(folder: Path, name: str) -> BookDeclaration:
    return BookDeclaration(name, folder / f"{name}.sqlite", folder, None)


def tried_at(declared: BookDeclaration) -> str | None:
    with DeckDatabase.open(declared.database_file) as database:
        return calendar_service.book_state(database).tried_at


def test_a_book_with_a_key_file_is_read_and_a_book_without_one_is_skipped_and_counted(tmp_path: Path) -> None:
    keyed, keyless = declaration(tmp_path, "personal"), declaration(tmp_path, "company")
    source = StandInSource([WORK], {WORK.id: [read(timed("w1", "review"), token="a", full=True)]})
    report = read_due_books([BookCalendar(keyed, KEY_FILE), BookCalendar(keyless, None)], MONDAY_MORNING, source)
    assert report == PassReport(read_count=1, keyless_count=1)
    assert tried_at(keyed) is not None and not keyless.database_file.exists()


def test_a_book_is_read_when_the_schedule_says_it_is_due_and_not_before(tmp_path: Path) -> None:
    book, clock = declaration(tmp_path, "personal"), MovingClock()
    source = StandInSource([WORK], {WORK.id: [read(token="a", full=True), read(token="b"), read(token="c")]})
    books = [BookCalendar(book, KEY_FILE)]

    def look() -> int:
        return read_due_books(books, clock.now, source, lambda declared: DeckDatabase.open(declared.database_file, clock=clock)).read_count

    assert look() == 1
    clock.pass_time(timedelta(minutes=29))
    assert look() == 0
    clock.pass_time(timedelta(minutes=1))
    assert look() == 1
    assert [asked.sync_token for asked in source.asked] == [None, "a"]


def test_a_book_that_fails_is_logged_by_kind_and_the_next_book_is_still_read(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    first, second = declaration(tmp_path, "first"), declaration(tmp_path, "second")
    stand_ins = iter([StandInSource([WORK], {WORK.id: [ValueError(f"{MARK} said")]}),
                      StandInSource([WORK], {WORK.id: [read(timed("w1", "review"), token="a", full=True)]})])
    current: list[StandInSource] = []

    class OneBookAtATime:
        """Each book is read with the next stand-in, which is taken when the list of its calendars is asked for."""

        def list_calendars(self, credentials_file: Path):
            current.append(next(stand_ins))
            return current[-1].list_calendars(credentials_file)

        def read_changes(self, *arguments):
            return current[-1].read_changes(*arguments)

    with caplog.at_level(logging.DEBUG):
        report = read_due_books([BookCalendar(first, KEY_FILE), BookCalendar(second, KEY_FILE)], MONDAY_MORNING,
                                OneBookAtATime())
    assert report.read_count == 1
    assert "error_ValueError" in caplog.text and MARK not in caplog.text


def test_the_books_are_the_declared_ones_with_the_key_file_the_configuration_names(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = write_declarations(tmp_path / "declared", **{"a.txt": f"personal {tmp_path}/p.sqlite {tmp_path} -\n"
                                                                   f"company {tmp_path}/c.sqlite {tmp_path} company\n"})
    config = {"deck_books_dir": str(folder), "deck_calendars": {
        "personal": {"credentials_file": "/keys/own.json"}, "company": {"credentials_file": ""}, "other": "no row"}}
    monkeypatch.setattr(_config, "get_config", fake_config(config))
    books = calendar_loop.declared_calendar_books()
    assert [(book.declaration.name, book.key_file) for book in books] == [("personal", Path("/keys/own.json")), ("company", None)]


def test_the_timer_looks_again_and_again_and_says_how_many_books_have_no_key_only_when_that_changes(
        tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    keyless = [BookCalendar(declaration(tmp_path, "company"), None)]

    async def run() -> None:
        task = asyncio.create_task(calendar_loop.calendar_loop(lambda: keyless, interval_sec=0.01))
        await asyncio.sleep(0.2)
        keyless.append(BookCalendar(declaration(tmp_path, "second"), None))
        await asyncio.sleep(0.2)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert task.cancelled()

    with caplog.at_level(logging.INFO):
        asyncio.run(run())
    said = [record.getMessage() for record in caplog.records if "without a key file" in record.getMessage()]
    assert said == ["deck calendar: books without a key file=1", "deck calendar: books without a key file=2"]


def test_a_look_that_fails_is_logged_and_the_timer_goes_on(caplog: pytest.LogCaptureFixture) -> None:
    looks: list[int] = []

    def books() -> list[BookCalendar]:
        looks.append(1)
        raise RuntimeError("declarations unreadable")

    async def run() -> None:
        task = asyncio.create_task(calendar_loop.calendar_loop(books, interval_sec=0.01))
        await asyncio.sleep(0.2)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    with caplog.at_level(logging.ERROR):
        asyncio.run(run())
    assert len(looks) > 1 and "deck calendar loop iteration failed" in caplog.text


async def nothing_owed() -> int:
    return 0


def test_start_loops_starts_the_timer_of_the_calendars_with_the_others_and_all_stop_when_cancelled(tmp_path: Path) -> None:
    async def run() -> list[asyncio.Task]:
        tasks = loops.start_loops(lambda: [], resend=nothing_owed, calendar_books=lambda: [], caldav_books=lambda: [], follow=nothing_owed)
        assert len(tasks) == 6 and not any(task.done() for task in tasks)
        await asyncio.sleep(0.05)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        return tasks

    assert all(task.cancelled() for task in asyncio.run(run()))
