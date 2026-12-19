"""Reading the calendars into a book: changes kept and removed, a full read that replaces, entries only Deck has that no read
touches, a calendar that cannot be read, and what is never logged."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Iterator

import pytest

from backend.deck.calendar_entry import DECK_CALENDAR_ID, CalendarEntry
from backend.deck.refused import Refused
from backend.deck.rules.calendar_schedule import FULL_SYNC_MAX_AGE
from backend.deck.service import calendar_service, calendar_sync_service
from backend.deck.store import calendar_rows
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
from backend.deck.store.migration_list import MIGRATIONS
from backend.google_calendar.calendar_failure import CalendarFailure
from backend.tests.deck.calendar_builders import (HOME, KEY_FILE, MARK, WORK, MovingClock, StandInSource, gone, read, timed,
                                                  whole_day, with_body)

WINDOW = (datetime(2026, 12, 14, tzinfo=timezone.utc), datetime(2026, 12, 28, tzinfo=timezone.utc))


@pytest.fixture
def clock() -> MovingClock:
    return MovingClock()


@pytest.fixture
def book(clock: MovingClock) -> Iterator[DeckDatabase]:
    with DeckDatabase.open(MEMORY_PATH, clock=clock) as opened:
        yield opened


def titles(book: DeckDatabase) -> list[str]:
    return [entry.title.removeprefix(f"{MARK} ") for entry in calendar_service.list_entries(book, *WINDOW)]


def sync(book: DeckDatabase, source: StandInSource):
    return calendar_sync_service.sync_book(book, KEY_FILE, source)


def test_the_tables_of_the_calendar_are_made_by_the_third_step(book: DeckDatabase) -> None:
    with book.reading() as connection:
        names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert {"calendar_entries", "calendar_syncs", "calendar_book_sync"} <= names
        assert connection.execute("SELECT name FROM schema_version WHERE version = 3").fetchone()[0] == "calendar"


def test_a_first_read_keeps_every_event_with_its_calendar_color_and_the_token_for_the_next_read(book: DeckDatabase) -> None:
    source = StandInSource([WORK, HOME], {
        WORK.id: [read(timed("w1", "review"), timed("w2", "lunch", "2026-12-16", recurring="series"), token="work-1", full=True)],
        HOME.id: [read(whole_day("h1", "trip", "2026-12-17", "2026-12-19"), token="home-1", full=True)],
    })
    report = sync(book, source)
    assert (report.calendar_count, report.unread_count, report.full_count, report.change_count) == (2, 0, 2, 3)
    assert titles(book) == ["review", "lunch", "trip"]
    first, second, third = calendar_service.list_entries(book, *WINDOW)
    assert (first.color, first.recurring_event_id, first.external_updated_at) == ("#9fe1e7", None, "2026-12-15T00:00:00.000Z")
    assert second.recurring_event_id == "series" and third.all_day and third.color is None
    assert [asked.sync_token for asked in source.asked] == [None, None]
    with book.reading() as connection:
        assert calendar_rows.sync_state_of(connection, WORK.id).sync_token == "work-1"


def test_a_later_read_sends_the_token_and_applies_a_change_a_new_event_and_a_deletion(book: DeckDatabase) -> None:
    source = StandInSource([WORK], {WORK.id: [
        read(timed("w1", "review"), timed("w2", "lunch", "2026-12-16"), timed("w3", "demo", "2026-12-17"), token="a", full=True),
        read(timed("w1", "review moved", "2026-12-18"), timed("w4", "dinner", "2026-12-19"), gone("w2"), token="b"),
    ]})
    sync(book, source)
    report = sync(book, source)
    assert (report.full_count, report.change_count) == (0, 3)
    assert source.asked[1].sync_token == "a"
    assert titles(book) == ["demo", "review moved", "dinner"]
    with book.reading() as connection:
        assert calendar_rows.sync_state_of(connection, WORK.id).sync_token == "b"


def test_a_deletion_of_an_event_never_kept_is_no_fault(book: DeckDatabase) -> None:
    source = StandInSource([WORK], {WORK.id: [read(gone("never-seen"), token="a", full=True)]})
    assert sync(book, source).change_count == 1
    assert titles(book) == []


def test_a_token_google_refused_makes_a_full_read_that_replaces_what_was_kept(book: DeckDatabase) -> None:
    source = StandInSource([WORK], {WORK.id: [
        read(timed("w1", "review"), timed("w2", "lunch", "2026-12-16"), token="a", full=True),
        read(timed("w2", "lunch", "2026-12-16"), timed("w5", "new", "2026-12-20"), token="c", full=True),
    ]})
    sync(book, source)
    report = sync(book, source)
    assert report.full_count == 1
    assert titles(book) == ["lunch", "new"]


def test_a_calendar_is_read_in_full_again_once_the_last_full_read_is_old(book: DeckDatabase, clock: MovingClock) -> None:
    source = StandInSource([WORK], {WORK.id: [read(timed("w1", "a"), token="a", full=True), read(token="b"),
                                              read(timed("w1", "a"), token="c", full=True)]})
    sync(book, source)
    clock.pass_time(FULL_SYNC_MAX_AGE - timedelta(days=1))
    sync(book, source)
    clock.pass_time(timedelta(days=1))
    sync(book, source)
    assert [asked.sync_token for asked in source.asked] == [None, "a", None]


def test_an_entry_only_deck_has_is_never_overwritten_or_deleted_by_a_read(book: DeckDatabase) -> None:
    mine = calendar_service.add_deck_entry(book, title="standing meeting", starts_at="2026-12-15T15:00:00+09:00",
                                           ends_at="2026-12-15T16:00:00+09:00")
    source = StandInSource([WORK], {WORK.id: [
        read(timed("w1", "review"), token="a", full=True), read(gone(mine.entry_id), token="b"),
        read(timed("w9", "other"), token="c", full=True)]})
    for _ in range(3):
        sync(book, source)
    kept = {entry.title: entry for entry in calendar_service.list_entries(book, *WINDOW)}
    assert "standing meeting" in kept and kept["standing meeting"].deck_only
    assert kept["standing meeting"].calendar_id == DECK_CALENDAR_ID
    assert not kept[f"{MARK} other"].deck_only


def test_a_write_from_a_calendar_does_not_change_an_entry_only_deck_has_even_under_its_id(book: DeckDatabase) -> None:
    mine = calendar_service.add_deck_entry(book, title="mine", starts_at="2026-12-15", ends_at="2026-12-16", all_day=True)
    impostor = CalendarEntry(mine.entry_id, DECK_CALENDAR_ID, None, "overwritten", "2026-12-20", "2026-12-21", True, None, None,
                             False)
    with book.transaction() as connection:
        calendar_rows.put_synced_entry(connection, impostor, (0, 1), "2026-12-14T09:00:00+00:00")
        calendar_rows.remove_synced_entry(connection, DECK_CALENDAR_ID, mine.entry_id)
        calendar_rows.remove_synced_entries_of(connection, DECK_CALENDAR_ID)
    assert titles(book) == ["mine"]


def test_a_calendar_the_owner_has_left_is_let_go_with_its_entries_and_the_rest_stay(book: DeckDatabase) -> None:
    calendar_service.add_deck_entry(book, title="mine", starts_at="2026-12-15", ends_at="2026-12-16", all_day=True)
    source = StandInSource([WORK, HOME], {
        WORK.id: [read(timed("w1", "review"), token="a", full=True), read(token="b")],
        HOME.id: [read(timed("h1", "trip"), token="a", full=True)],
    })
    sync(book, source)
    source.calendars = [WORK]
    sync(book, source)
    assert titles(book) == ["mine", "review"]
    with book.reading() as connection:
        assert calendar_rows.sync_state_of(connection, HOME.id) is None


def test_a_calendar_that_cannot_be_read_keeps_what_it_had_and_is_counted_while_the_others_are_read(book: DeckDatabase) -> None:
    broken = CalendarFailure("api_http_500", 500)
    source = StandInSource([WORK, HOME], {
        WORK.id: [read(timed("w1", "review"), token="a", full=True), read(timed("w2", "lunch", "2026-12-16"), token="b"),
                  read(token="c")],
        HOME.id: [read(timed("h1", "trip", "2026-12-17"), token="a", full=True), broken, read(token="c")],
    })
    sync(book, source)
    report = sync(book, source)
    assert (report.calendar_count, report.unread_count) == (2, 1)
    assert titles(book) == ["review", "lunch", "trip"]
    assert calendar_service.unread_calendar_count(book) == 1
    assert calendar_service.book_state(book).synced_at is not None
    sync(book, source)
    assert calendar_service.unread_calendar_count(book) == 0
    assert source.asked[-1].sync_token == "a"


def test_a_read_in_which_not_one_calendar_can_be_read_fails_and_leaves_the_book_as_it_was(book: DeckDatabase) -> None:
    source = StandInSource([WORK], {WORK.id: [CalendarFailure("api_http_500", 500)]})
    with pytest.raises(CalendarFailure):
        sync(book, source)
    state = calendar_service.book_state(book)
    assert state.tried_at is not None and state.synced_at is None


def test_a_failure_of_the_key_stops_the_read_whole(book: DeckDatabase) -> None:
    source = StandInSource([WORK, HOME], {WORK.id: [CalendarFailure("token_http_400", 400)], HOME.id: []})
    with pytest.raises(CalendarFailure) as raised:
        sync(book, source)
    assert raised.value.reason == "token_http_400" and len(source.asked) == 1


def test_an_unexpected_error_is_told_by_its_kind_only(book: DeckDatabase, caplog: pytest.LogCaptureFixture) -> None:
    source = StandInSource([WORK], {WORK.id: [ValueError(f"{MARK} what Google said")]})
    with caplog.at_level(logging.DEBUG), pytest.raises(CalendarFailure) as raised:
        sync(book, source)
    assert raised.value.reason == "error_ValueError"
    assert MARK not in caplog.text and "error_ValueError" in caplog.text


def test_a_read_leaves_one_log_line_of_counts_and_nothing_an_event_says(book: DeckDatabase, caplog: pytest.LogCaptureFixture) -> None:
    source = StandInSource([WORK], {WORK.id: [read(timed("w1", "review"), token="a", full=True)]})
    with caplog.at_level(logging.DEBUG):
        sync(book, source)
    lines = [record.getMessage() for record in caplog.records if record.name == calendar_sync_service.logger.name]
    assert lines == ["deck calendar: calendars=1 unread=0 full=1 changes=1 ms=" + lines[0].rsplit("=", 1)[1]]
    assert MARK not in caplog.text and WORK.id not in caplog.text


def test_a_second_read_of_the_same_book_while_one_runs_does_nothing(book: DeckDatabase) -> None:
    inner: list = []

    class Reentrant(StandInSource):
        def list_calendars(self, credentials_file):
            inner.append(sync(book, self))
            return super().list_calendars(credentials_file)

    assert sync(book, Reentrant([WORK], {WORK.id: [read(token="a", full=True)]})) is not None
    assert inner == [None]


def test_an_entry_only_deck_has_is_kept_with_its_fields_and_asks_for_a_title_and_a_real_time(book: DeckDatabase) -> None:
    entry = calendar_service.add_deck_entry(book, title="  planning  ", starts_at="2026-12-15T15:00:00+09:00",
                                            ends_at="2026-12-15T15:00:00+09:00")
    assert (entry.title, entry.calendar_id, entry.deck_only, entry.color) == ("planning", DECK_CALENDAR_ID, True, None)
    assert entry.entry_id.startswith("deck-") and calendar_service.has_entries(book)
    cases = [
        (dict(title=" ", starts_at="2026-12-15", ends_at="2026-12-16", all_day=True), ["missing_field:title"]),
        (dict(title="x", starts_at="soon", ends_at="2026-12-16T10:00:00+09:00"), ["invalid_time:starts_at"]),
        (dict(title="x", starts_at="2026-12-15T10:00:00+09:00", ends_at="2026-12-15T09:00:00+09:00"), ["end_before_start"]),
        (dict(title="x", starts_at="2026-12-15", ends_at="2026-12-15", all_day=True), ["end_before_start"]),
        (dict(title="x", starts_at="2026-12-15T10:00:00+09:00", ends_at="2026-12-16T10:00:00+09:00", all_day=True),
         ["invalid_time:starts_at", "invalid_time:ends_at"]),
    ]
    for fields, codes in cases:
        with pytest.raises(Refused) as refused:
            calendar_service.add_deck_entry(book, **fields)
        assert refused.value.codes == codes
    assert len(calendar_service.list_entries(book, *WINDOW)) == 1


def test_entries_come_by_their_start_and_only_those_that_reach_into_the_window(book: DeckDatabase) -> None:
    source = StandInSource([WORK], {WORK.id: [read(
        timed("late", "late", "2026-12-20"), timed("early", "early", "2026-12-15"), timed("before", "before", "2026-12-10"),
        timed("after", "after", "2026-12-30"), whole_day("edge", "edge", "2026-12-13", "2026-12-14"),
        whole_day("in", "in", "2026-12-13", "2026-12-15"), token="a", full=True)]})
    sync(book, source)
    assert titles(book) == ["in", "early", "late"]


def test_what_the_calendar_holds_of_an_event_is_kept_with_the_name_of_its_calendar_and_a_later_read_replaces_it(book: DeckDatabase) -> None:
    source = StandInSource([WORK], {WORK.id: [
        read(with_body(timed("w1", "review")), timed("w2", "lunch", "2026-12-16"), token="a", full=True),
        read(timed("w1", "review"), token="b")]})
    sync(book, source)
    review, lunch = calendar_service.list_entries(book, *WINDOW)
    assert (review.location, review.description, review.calendar_name) == (f"{MARK} room 4", f"{MARK} agenda\nsecond line", "Work")
    assert [tuple(guest) for guest in review.guests] == [(f"{MARK} Aki", "aki@example.com", "accepted"), (None, "bo@example.com", None)]
    assert review.html_link == "https://www.google.com/calendar/event?eid=abc"
    assert tuple(review.organizer) == (f"{MARK} Cy", "cy@example.com", None) and review.meeting_url == "https://meet.google.com/abc-defg-hij"
    assert [tuple(item) for item in review.attachments] == [(f"{MARK} slides", "https://drive.google.com/file/d/1/view")]
    assert (lunch.location, lunch.description, lunch.guests, lunch.html_link, lunch.calendar_name) == (None, None, (), None, "Work")
    assert (lunch.organizer, lunch.meeting_url, lunch.attachments) == (None, None, ())
    sync(book, source)
    assert calendar_service.list_entries(book, *WINDOW)[0].description is None
    replaced = calendar_service.list_entries(book, *WINDOW)[0]
    assert (replaced.guests, replaced.organizer, replaced.meeting_url, replaced.attachments) == ((), None, None, ())


def test_an_entry_only_deck_has_holds_none_of_it(book: DeckDatabase) -> None:
    entry = calendar_service.add_deck_entry(book, title="planning", starts_at="2026-12-15T15:00:00+09:00", ends_at="2026-12-15T16:00:00+09:00")
    empty = (None, None, (), None, None, None, None, ())
    assert (entry.location, entry.description, entry.guests, entry.html_link, entry.calendar_name, entry.organizer, entry.meeting_url,
            entry.attachments) == empty
    kept, = calendar_service.list_entries(book, *WINDOW)
    assert (kept.location, kept.description, kept.guests, kept.html_link, kept.calendar_name, kept.organizer, kept.meeting_url,
            kept.attachments) == empty


def test_the_name_of_a_calendar_that_cannot_be_read_is_kept_for_the_next_read(book: DeckDatabase) -> None:
    source = StandInSource([WORK], {WORK.id: [CalendarFailure("api_http_500", 500)]})
    with pytest.raises(CalendarFailure):
        sync(book, source)
    with book.reading() as connection:
        assert calendar_rows.sync_state_of(connection, WORK.id).name == "Work"


def test_the_first_read_after_the_step_that_adds_the_content_is_a_full_one_and_fills_the_entries_already_kept(tmp_path, clock: MovingClock) -> None:
    path = tmp_path / "deck.sqlite"
    with DeckDatabase.open(path, clock=clock, migrations_to_take=tuple(step for step in MIGRATIONS if step.name != "calendar_body")) as old:
        with old.transaction() as connection:
            connection.execute("INSERT INTO calendar_entries (calendar_id, entry_id, title, starts_at, ends_at, all_day, deck_only, span_start, "
                               "span_end, created_at, updated_at) VALUES (?, 'w1', 'review', '2026-12-15T10:00:00+09:00', "
                               "'2026-12-15T11:00:00+09:00', 0, 0, 1771117200, 1771120800, 'then', 'then')", (WORK.id,))
            connection.execute("INSERT INTO calendar_syncs (calendar_id, color, sync_token, full_synced_at, synced_at) VALUES (?, '#9fe1e7', "
                               "'token-before', ?, ?)", (WORK.id, clock.now.isoformat(), clock.now.isoformat()))
    source = StandInSource([WORK], {WORK.id: [read(with_body(timed("w1", "review")), token="token-after", full=True)]})
    with DeckDatabase.open(path, clock=clock) as book:
        sync(book, source)
        review, = calendar_service.list_entries(book, *WINDOW)
        assert (review.location, review.calendar_name, review.meeting_url) == (f"{MARK} room 4", "Work", "https://meet.google.com/abc-defg-hij")
    assert [asked.sync_token for asked in source.asked] == [None]
