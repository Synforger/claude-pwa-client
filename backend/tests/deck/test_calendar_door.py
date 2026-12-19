"""What the calendar doors answer from a book: the fields of an event, the errors of `/calendar/events`, the read on
opening the screen when the last try is old, and what is shown when that read fails."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Iterator

import pytest
from fastapi import HTTPException, Response

from backend._common import config as _config
from backend.deck import calendar_door
from backend.deck.book_declaration import BookDeclaration
from backend.deck.service import calendar_service, calendar_sync_service
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
from backend.google_calendar.calendar_failure import CalendarFailure
from backend.tests.async_run import run
from backend.tests.deck.calendar_builders import (KEY_FILE, MARK, WORK, MovingClock, StandInSource, read,
                                                  timed, whole_day, with_body)
from backend.tests.deck.test_book_backup_loops import fake_config

FROM, TO = "2026-12-14T00:00:00+09:00", "2026-12-28T00:00:00+09:00"


@pytest.fixture
def clock() -> MovingClock:
    return MovingClock()


@pytest.fixture
def book(clock: MovingClock) -> Iterator[DeckDatabase]:
    with DeckDatabase.open(MEMORY_PATH, clock=clock) as opened:
        yield opened


@pytest.fixture
def keyed(monkeypatch: pytest.MonkeyPatch):
    """The book `personal` has a key file; any other has none."""
    monkeypatch.setattr(_config, "get_config", fake_config({"deck_calendars": {"personal": {"credentials_file": str(KEY_FILE)}}}))


def ask(book: DeckDatabase, source: StandInSource | None, clock: MovingClock, name: str = "personal",
        time_from: str = FROM, time_to: str = TO) -> tuple[dict, Response]:
    response = Response()
    answer = run(calendar_door.read_calendar(response, name, book, time_from, time_to, reader=source, now=clock.now))
    return answer, response


def refused(book: DeckDatabase, clock: MovingClock, name: str = "personal", **times: str) -> tuple[int, str]:
    with pytest.raises(HTTPException) as raised:
        ask(book, None, clock, name, **times)
    return raised.value.status_code, raised.value.detail["code"]


def test_the_first_open_reads_the_calendars_and_answers_the_fields_of_an_event_and_marks_the_answer_no_store(
        book: DeckDatabase, clock: MovingClock, keyed: None) -> None:
    source = StandInSource([WORK], {WORK.id: [read(with_body(timed("w1", "review")), whole_day("w2", "trip", "2026-12-17", "2026-12-19"),
                                                  token="a", full=True)]})
    answer, response = ask(book, source, clock)
    assert answer == {"unread_calendars": 0, "events": [
        {"id": "w1", "color": "#9fe1e7", "title": f"{MARK} review", "start": "2026-12-15T10:00:00+09:00",
         "end": "2026-12-15T11:00:00+09:00", "all_day": False, "location": f"{MARK} room 4", "description": f"{MARK} agenda\nsecond line",
         "guests": [{"name": f"{MARK} Aki", "email": "aki@example.com", "response": "accepted"},
                    {"name": None, "email": "bo@example.com", "response": None}],
         "calendar_name": "Work", "html_link": "https://www.google.com/calendar/event?eid=abc",
         "organizer": {"name": f"{MARK} Cy", "email": "cy@example.com"}, "meeting_url": "https://meet.google.com/abc-defg-hij",
         "attachments": [{"title": f"{MARK} slides", "url": "https://drive.google.com/file/d/1/view"}]},
        {"id": "w2", "color": "#9fe1e7", "title": f"{MARK} trip", "start": "2026-12-17", "end": "2026-12-19", "all_day": True,
         "location": None, "description": None, "guests": [], "calendar_name": "Work", "html_link": None, "organizer": None,
         "meeting_url": None, "attachments": []}]}
    assert response.headers["cache-control"] == "no-store"


def test_a_second_open_within_ten_minutes_answers_from_the_book_and_one_after_them_reads_again(
        book: DeckDatabase, clock: MovingClock, keyed: None) -> None:
    source = StandInSource([WORK], {WORK.id: [read(timed("w1", "review"), token="a", full=True),
                                              read(timed("w2", "lunch", "2026-12-16"), token="b")]})
    ask(book, source, clock)
    clock.pass_time(timedelta(minutes=9))
    assert [event["id"] for event in ask(book, source, clock)[0]["events"]] == ["w1"]
    clock.pass_time(timedelta(minutes=1))
    assert [event["id"] for event in ask(book, source, clock)[0]["events"]] == ["w1", "w2"]
    assert len(source.asked) == 2


def test_when_the_read_on_opening_fails_the_entries_of_the_book_are_shown_and_a_book_never_read_is_unreachable(
        book: DeckDatabase, clock: MovingClock, keyed: None, caplog: pytest.LogCaptureFixture) -> None:
    broken = StandInSource([WORK], {WORK.id: [CalendarFailure("api_http_500", 500)]})
    with pytest.raises(HTTPException) as raised:
        ask(book, broken, clock)
    assert (raised.value.status_code, raised.value.detail["code"]) == (502, "calendar_unreachable")
    source = StandInSource([WORK], {WORK.id: [read(timed("w1", "review"), token="a", full=True),
                                              CalendarFailure("api_http_500", 500)]})
    clock.pass_time(timedelta(minutes=10))
    ask(book, source, clock)
    clock.pass_time(timedelta(minutes=10))
    with caplog.at_level(logging.DEBUG):
        answer, _ = ask(book, source, clock)
    assert [event["id"] for event in answer["events"]] == ["w1"] and answer["unread_calendars"] == 1
    assert MARK not in caplog.text


def test_a_book_never_read_well_is_unreachable_at_every_open_even_when_the_open_does_not_try_a_read(
        book: DeckDatabase, clock: MovingClock, keyed: None) -> None:
    broken = StandInSource([WORK], {WORK.id: [CalendarFailure("api_http_500", 500)]})
    with pytest.raises(HTTPException):
        ask(book, broken, clock)
    clock.pass_time(timedelta(minutes=1))
    quiet = StandInSource([WORK], {WORK.id: []})
    with pytest.raises(HTTPException) as again:
        ask(book, quiet, clock)
    assert (again.value.status_code, again.value.detail["code"]) == (502, "calendar_unreachable")
    assert len(broken.asked) == 1 and quiet.asked == []


def test_a_book_whose_only_reads_were_the_timers_and_failed_is_unreachable_at_the_open_too(
        book: DeckDatabase, clock: MovingClock, keyed: None) -> None:
    with pytest.raises(CalendarFailure):
        calendar_sync_service.sync_book(book, KEY_FILE, StandInSource([WORK], {WORK.id: [CalendarFailure("api_http_500", 500)]}))
    quiet = StandInSource([WORK], {WORK.id: []})
    with pytest.raises(HTTPException) as raised:
        ask(book, quiet, clock)
    assert (raised.value.status_code, raised.value.detail["code"]) == (502, "calendar_unreachable")
    assert quiet.asked == []


def test_a_book_never_read_well_is_unreachable_while_another_read_runs_and_a_deck_only_entry_does_not_hide_it(
        book: DeckDatabase, clock: MovingClock, keyed: None, monkeypatch: pytest.MonkeyPatch) -> None:
    calendar_service.add_deck_entry(book, title="standing meeting", starts_at="2026-12-15T15:00:00+09:00",
                                    ends_at="2026-12-15T16:00:00+09:00")
    monkeypatch.setattr(calendar_sync_service, "sync_book", lambda *arguments: None)
    with pytest.raises(HTTPException) as raised:
        ask(book, None, clock)
    assert (raised.value.status_code, raised.value.detail["code"]) == (502, "calendar_unreachable")


def test_a_calendar_that_could_not_be_read_is_counted_in_the_answer(book: DeckDatabase, clock: MovingClock, keyed: None) -> None:
    other = WORK._replace(id="other@example.com")
    source = StandInSource([WORK, other], {WORK.id: [read(timed("w1", "review"), token="a", full=True)],
                                           other.id: [CalendarFailure("api_http_403", 403)]})
    answer, _ = ask(book, source, clock)
    assert (len(answer["events"]), answer["unread_calendars"]) == (1, 1)


def test_a_book_with_no_key_file_and_no_entry_is_not_configured_and_one_with_an_entry_answers_it(
        book: DeckDatabase, clock: MovingClock, keyed: None) -> None:
    assert refused(book, clock, name="company") == (404, "calendar_not_configured")
    calendar_service.add_deck_entry(book, title="standing meeting", starts_at="2026-12-15T15:00:00+09:00",
                                    ends_at="2026-12-15T16:00:00+09:00")
    answer, _ = ask(book, None, clock, name="company")
    assert [event["title"] for event in answer["events"]] == ["standing meeting"]
    assert answer["events"][0]["color"] is None and answer["unread_calendars"] == 0


def test_a_range_with_no_offset_or_empty_or_longer_than_sixty_two_days_is_refused(
        book: DeckDatabase, clock: MovingClock, keyed: None) -> None:
    assert refused(book, clock, time_from="2026-12-14T00:00:00") == (400, "calendar_bad_range")
    assert refused(book, clock, time_to=FROM) == (400, "calendar_bad_range")
    assert refused(book, clock, time_to="2027-03-01T00:00:00+09:00") == (400, "calendar_bad_range")
    assert refused(book, clock, time_from="soon") == (400, "calendar_bad_range")


def test_the_answer_of_a_read_holds_only_the_range_asked_for(book: DeckDatabase, clock: MovingClock, keyed: None) -> None:
    source = StandInSource([WORK], {WORK.id: [read(timed("in", "in", "2026-12-20"), timed("out", "out", "2027-01-20"),
                                                  token="a", full=True)]})
    answer, _ = ask(book, source, clock)
    assert [event["id"] for event in answer["events"]] == ["in"]


def _declared(name: str) -> BookDeclaration:
    return BookDeclaration(name, MEMORY_PATH, MEMORY_PATH, None)


def test_the_screens_read_of_many_books_merges_their_events_and_a_book_that_cannot_be_read_does_not_fail_the_others(
        clock: MovingClock, keyed: None) -> None:
    """`personal` has a key file whose read fails, `empty` has neither a key file nor an entry, `own` has an entry of Deck's own."""
    with (DeckDatabase.open(MEMORY_PATH, clock=clock) as personal, DeckDatabase.open(MEMORY_PATH, clock=clock) as empty,
          DeckDatabase.open(MEMORY_PATH, clock=clock) as own):
        calendar_service.add_deck_entry(own, title="board", starts_at="2026-12-16T09:00:00+09:00", ends_at="2026-12-16T10:00:00+09:00")
        broken = StandInSource([WORK], {WORK.id: [CalendarFailure("api_http_500", 500)]})
        books = [(_declared("personal"), personal), (_declared("empty"), empty), (_declared("own"), own)]
        response = Response()
        answer = run(calendar_door.read_calendars(response, books, FROM, TO, reader=broken, now=clock.now))
    assert [(event["book"], event["title"]) for event in answer["events"]] == [("own", "board")]
    assert answer["books"] == [{"book": "personal", "unread_calendars": 0, "error": "calendar_unreachable"},
                               {"book": "empty", "unread_calendars": 0, "error": "calendar_not_configured"},
                               {"book": "own", "unread_calendars": 0, "error": None}]
    assert response.headers["cache-control"] == "no-store"


def test_the_screens_read_of_many_books_refuses_a_bad_range_once_for_all_of_them(clock: MovingClock) -> None:
    with pytest.raises(HTTPException) as raised:
        run(calendar_door.read_calendars(Response(), [], TO, FROM))
    assert (raised.value.status_code, raised.value.detail["code"]) == (400, "calendar_bad_range")
