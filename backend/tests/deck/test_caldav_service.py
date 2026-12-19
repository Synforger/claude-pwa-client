"""Deck's own events in the CalDAV calendar of a book: only the events no calendar holds are written, the kind of a failure is kept
in the book while the events stay, a good write clears it, and nothing a log says holds a password, an address or an event's words."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from backend.caldav import UNREACHABLE, CalDavCalendar, CalDavFailure
from backend.deck.calendar_entry import DECK_CALENDAR_ID, CalendarEntry
from backend.deck.rules import calendar_times
from backend.deck.service import caldav_service, calendar_service
from backend.deck.store import calendar_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.tests.caldav.stand_in_caldav import DECK, PASSWORD, USER, StandInCalDav

MARK = "zzprivate"


def key_file(folder: Path, server: StandInCalDav, password: str = PASSWORD) -> Path:
    path = folder / "key.json"
    path.write_text(json.dumps({"url": server.url, "username": USER, "password": password}), encoding="utf-8")
    return path


def add(database: DeckDatabase, title: str, day: int = 21) -> CalendarEntry:
    return calendar_service.add_deck_entry(database, title=title, starts_at=f"2026-12-{day}T10:00:00+09:00",
                                           ends_at=f"2026-12-{day}T11:00:00+09:00")


def keep_google_entry(database: DeckDatabase) -> None:
    entry = CalendarEntry("g1", "work@example.com", None, "From Google", "2026-12-21T10:00:00+09:00", "2026-12-21T11:00:00+09:00",
                          False, None, None, False)
    with database.transaction() as connection:
        calendar_rows.put_synced_entry(connection, entry, calendar_times.span_of(entry.starts_at, entry.ends_at, False), database.now())


def failed_reason(database: DeckDatabase) -> str | None:
    with database.reading() as connection:
        state = calendar_rows.sync_state_of(connection, DECK_CALENDAR_ID)
    return None if state is None else state.failed_reason


def test_only_the_events_no_calendar_holds_are_written_and_the_book_notes_a_good_write(tmp_path: Path, database: DeckDatabase) -> None:
    with StandInCalDav() as server:
        added = add(database, "Review")
        keep_google_entry(database)
        report = caldav_service.mirror_book(database, key_file(tmp_path, server))
        assert report is not None and (report.put_count, report.deleted_count) == (1, 0)
        assert list(server.events_of(DECK)) == [f"{added.entry_id}.ics"]
        assert failed_reason(database) is None and calendar_service.unread_calendar_count(database) == 0


def test_an_event_added_changed_in_the_book_or_removed_there_is_the_same_in_the_calendar_after_the_next_write(tmp_path: Path,
                                                                                                           database: DeckDatabase) -> None:
    with StandInCalDav() as server:
        keys = key_file(tmp_path, server)
        first, second = add(database, "Review"), add(database, "Trip", 22)
        caldav_service.mirror_book(database, keys)
        with database.transaction() as connection:
            connection.execute("UPDATE calendar_entries SET title = 'Moved' WHERE entry_id = ?", (first.entry_id,))
            connection.execute("DELETE FROM calendar_entries WHERE entry_id = ?", (second.entry_id,))
        report = caldav_service.mirror_book(database, keys)
        assert report is not None and (report.put_count, report.deleted_count) == (1, 1)
        assert list(server.events_of(DECK)) == [f"{first.entry_id}.ics"] and "SUMMARY:Moved" in server.events_of(DECK)[f"{first.entry_id}.ics"]


def test_a_failed_write_keeps_the_events_notes_its_kind_in_the_book_and_the_next_good_write_clears_it(tmp_path: Path,
                                                                                                database: DeckDatabase) -> None:
    with StandInCalDav() as server:
        add(database, "Review")
        with pytest.raises(CalDavFailure):
            caldav_service.mirror_book(database, key_file(tmp_path, server, "wrong"))
        assert failed_reason(database) == "caldav_refused" and calendar_service.unread_calendar_count(database) == 1
        assert len(calendar_service.list_entries(database, *_window())) == 1
        server.status_for["REPORT"] = 503
        with pytest.raises(CalDavFailure):
            caldav_service.mirror_book(database, key_file(tmp_path, server))
        assert failed_reason(database) == "caldav_unreachable"
        server.status_for.clear()
        caldav_service.mirror_book(database, key_file(tmp_path, server))
        assert failed_reason(database) is None and calendar_service.unread_calendar_count(database) == 0


def _window():
    from datetime import datetime, timezone
    return datetime(2026, 12, 1, tzinfo=timezone.utc), datetime(2027, 1, 1, tzinfo=timezone.utc)


def test_a_key_file_that_cannot_be_used_is_refused_and_noted(tmp_path: Path, database: DeckDatabase) -> None:
    path = tmp_path / "key.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(CalDavFailure) as raised:
        caldav_service.mirror_book(database, path)
    assert raised.value.detail == "key_unreadable" and failed_reason(database) == "caldav_refused"


def test_a_failure_nobody_expected_is_noted_by_its_kind_alone(tmp_path: Path, database: DeckDatabase, caplog: pytest.LogCaptureFixture) -> None:
    with StandInCalDav() as server:
        def broken(_key: object) -> CalDavCalendar:
            raise ValueError(f"{MARK} {server.url}")

        with caplog.at_level(logging.INFO), pytest.raises(CalDavFailure) as raised:
            caldav_service.mirror_book(database, key_file(tmp_path, server), calendar_of=broken)
        assert raised.value.reason == UNREACHABLE and raised.value.detail == "error_ValueError"
        assert failed_reason(database) == "caldav_unreachable"
        assert MARK not in caplog.text and server.url not in caplog.text and MARK not in str(raised.value)


def test_nothing_a_log_says_holds_the_password_the_address_or_an_events_words(tmp_path: Path, database: DeckDatabase,
                                                                                caplog: pytest.LogCaptureFixture) -> None:
    with StandInCalDav() as server:
        add(database, f"{MARK} secret meeting")
        with caplog.at_level(logging.DEBUG):
            caldav_service.mirror_book(database, key_file(tmp_path, server))
            server.status_for["PUT"] = 500
            add(database, f"{MARK} another", 23)
            with pytest.raises(CalDavFailure):
                caldav_service.mirror_book(database, key_file(tmp_path, server))
        assert "deck caldav: put=1 deleted=0 kept=0" in caplog.text and "deck caldav: failed reason=caldav_unreachable detail=put_http_500" in caplog.text
        for secret in (MARK, PASSWORD, USER, server.url, "127.0.0.1"):
            assert secret not in caplog.text


def test_a_second_write_of_the_same_book_while_one_runs_does_nothing(tmp_path: Path, database: DeckDatabase) -> None:
    with StandInCalDav() as server:
        keys = key_file(tmp_path, server)
        inner: list[object] = []

        def calendar_of(key):
            inner.append(caldav_service.mirror_book(database, keys))
            return CalDavCalendar(key, timeout_sec=5.0)

        add(database, "Review")
        assert caldav_service.mirror_book(database, keys, calendar_of=calendar_of) is not None
        assert inner == [None]
