"""The timer that writes Deck's own events to the CalDAV calendar of each book: which books it writes, that a book with no key file is
skipped and counted once, that a failure of one does not stop the others, that an event added wakes it at once, that the key files
are found by the book's name, and that it starts with Deck's other timers and stops when cancelled."""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

import pytest

from backend._common import paths
from backend.deck import caldav_loop, caldav_wake
from backend.deck.book_declaration import BookDeclaration
from backend.deck.caldav_loop import CaldavBook, PassReport, write_books
from backend.deck.service import calendar_service
from backend.deck.store import caldav_keys
from backend.deck.store.deck_database import DeckDatabase
from backend.tests.caldav.stand_in_caldav import DECK, PASSWORD, USER, StandInCalDav


def declaration(folder: Path, name: str) -> BookDeclaration:
    return BookDeclaration(name, folder / f"{name}.sqlite", folder, None)


def key_file(folder: Path, name: str, server: StandInCalDav, password: str = PASSWORD) -> Path:
    path = folder / f"deck-caldav-{name}.json"
    path.write_text(json.dumps({"url": server.url, "username": USER, "password": password}), encoding="utf-8")
    return path


def open_declared(declared: BookDeclaration) -> DeckDatabase:
    return DeckDatabase.open(declared.database_file)


def add(declared: BookDeclaration, title: str) -> None:
    with open_declared(declared) as database:
        calendar_service.add_deck_entry(database, title=title, starts_at="2026-12-21T10:00:00+09:00", ends_at="2026-12-21T11:00:00+09:00")


def test_a_book_with_a_key_file_is_written_and_a_book_without_one_is_skipped_and_counted(tmp_path: Path) -> None:
    keyed, keyless = declaration(tmp_path, "personal"), declaration(tmp_path, "company")
    with StandInCalDav() as server:
        add(keyed, "Review")
        report = write_books([CaldavBook(keyed, key_file(tmp_path, "personal", server)), CaldavBook(keyless, None)], open_declared)
        assert report == PassReport(written_count=1, failed_count=0, keyless_count=1)
        assert len(server.events_of(DECK)) == 1 and not keyless.database_file.exists()


def test_a_book_that_fails_is_counted_and_the_next_book_is_still_written(tmp_path: Path) -> None:
    first, second = declaration(tmp_path, "first"), declaration(tmp_path, "second")
    with StandInCalDav() as refusing, StandInCalDav() as welcoming:
        add(first, "One")
        add(second, "Two")
        report = write_books([CaldavBook(first, key_file(tmp_path, "first", refusing, "wrong")),
                              CaldavBook(second, key_file(tmp_path, "second", welcoming))], open_declared)
        assert report == PassReport(written_count=1, failed_count=1, keyless_count=0)
        assert len(welcoming.events_of(DECK)) == 1


def test_the_key_file_of_a_book_is_found_by_the_books_name_in_the_folder_of_keys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(paths, "SECRETS_DIR", tmp_path)
    (tmp_path / "deck-caldav-personal.json").write_text("{}", encoding="utf-8")
    assert caldav_keys.key_file_of("personal") == tmp_path / "deck-caldav-personal.json"
    assert caldav_keys.key_file_of("company") is None
    assert caldav_keys.key_file_of("../personal") is None and caldav_keys.key_file_of("") is None


def test_the_loop_writes_at_once_and_again_when_an_event_is_added_without_waiting_for_the_interval(tmp_path: Path,
                                                                                                  caplog: pytest.LogCaptureFixture) -> None:
    keyed, keyless = declaration(tmp_path, "personal"), declaration(tmp_path, "company")

    async def run(server: StandInCalDav) -> None:
        books = [CaldavBook(keyed, key_file(tmp_path, "personal", server)), CaldavBook(keyless, None)]
        task = asyncio.create_task(caldav_loop.caldav_loop(lambda: books, open_book=open_declared, interval_sec=3600))
        await _until(lambda: DECK in server.calendars)
        await asyncio.to_thread(add, keyed, "Review")
        await _until(lambda: len(server.events_of(DECK)) == 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    with StandInCalDav() as server, caplog.at_level(logging.INFO):
        asyncio.run(run(server))
    assert caplog.text.count("deck caldav: books without a key file=1") == 1


async def _until(condition, seconds: float = 10.0) -> None:
    for _ in range(int(seconds / 0.05)):
        if condition():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("the loop did not do it in time")


def test_asking_for_a_pass_with_no_patrol_running_does_nothing() -> None:
    caldav_wake.request_pass()
