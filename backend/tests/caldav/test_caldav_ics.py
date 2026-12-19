"""The calendar file Deck writes for an event: what it holds, that it is escaped and folded as RFC 5545 says, and that an event
is read back from what a server may have changed in it."""
from __future__ import annotations

from datetime import datetime, timezone

from backend.caldav.caldav_event import CalDavEvent
from backend.caldav.caldav_ics import event_of, ics_of

STAMP = datetime(2026, 12, 20, 5, 0, tzinfo=timezone.utc)
TIMED = CalDavEvent("deck-1", "Review", "2026-12-21T10:00:00+09:00", "2026-12-21T11:30:00+09:00", False)
WHOLE_DAYS = CalDavEvent("deck-2", "Trip", "2026-12-24", "2026-12-27", True)


def test_a_timed_event_is_written_in_utc_and_an_event_of_whole_days_as_dates() -> None:
    timed, days = ics_of(TIMED, STAMP), ics_of(WHOLE_DAYS, STAMP)
    assert "DTSTART:20261221T010000Z\r\nDTEND:20261221T023000Z\r\n" in timed
    assert "DTSTART;VALUE=DATE:20261224\r\nDTEND;VALUE=DATE:20261227\r\n" in days
    assert timed.startswith("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n") and timed.endswith("END:VEVENT\r\nEND:VCALENDAR\r\n")
    assert "UID:deck-1\r\n" in timed and "DTSTAMP:20261220T050000Z\r\n" in timed


def test_what_is_written_reads_back_as_the_same_event() -> None:
    for event in (TIMED, WHOLE_DAYS):
        read = event_of(ics_of(event, STAMP))
        assert read is not None and read.same_as(event) and read.uid == event.uid


def test_text_is_escaped_and_a_title_with_a_line_break_survives() -> None:
    title = "a;b,c\\d\ne zz"
    text = ics_of(TIMED._replace(title=title), STAMP)
    assert "SUMMARY:a\\;b\\,c\\\\d\\ne zz\r\n" in text
    assert event_of(text).title == title


def test_a_long_title_is_folded_at_75_octets_without_cutting_a_character_and_reads_back_whole() -> None:
    title = "会議" * 60 + " plain " + "x" * 90
    text = ics_of(TIMED._replace(title=title), STAMP)
    lines = text.split("\r\n")
    assert all(len(line.encode("utf-8")) <= 75 for line in lines)
    assert any(line.startswith(" ") for line in lines)
    assert event_of(text).title == title


def test_an_event_is_read_from_a_text_the_server_rewrote() -> None:
    text = ("BEGIN:VCALENDAR\nPRODID:-//Other//EN\nBEGIN:VEVENT\nX-APPLE-STRUCTURED:1\nUID:deck-1\n"
            "DTSTART;TZID=Asia/Tokyo:20261221T100000\nDTEND;TZID=Asia/Tokyo:20261221T113000\n"
            "SUMMARY:Rev\n iew\nBEGIN:VALARM\nSUMMARY:an alarm\nEND:VALARM\nEND:VEVENT\nEND:VCALENDAR\n")
    read = event_of(text)
    assert read is not None and read.same_as(TIMED) and read.title == "Review"


def test_a_text_without_a_name_or_a_start_or_with_a_floating_time_is_no_event() -> None:
    assert event_of("BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n") is None
    assert event_of("BEGIN:VEVENT\r\nSUMMARY:x\r\nDTSTART:20261221T010000Z\r\nEND:VEVENT\r\n") is None
    assert event_of("BEGIN:VEVENT\r\nUID:a\r\nDTSTART:20261221T010000\r\nEND:VEVENT\r\n") is None


def test_two_events_are_the_same_when_title_moments_and_kind_agree_whatever_the_offset() -> None:
    other_offset = TIMED._replace(uid="x", starts_at="2026-12-21T01:00:00+00:00", ends_at="2026-12-21T02:30:00+00:00")
    assert TIMED.same_as(other_offset)
    assert not TIMED.same_as(TIMED._replace(title="Other"))
    assert not TIMED.same_as(TIMED._replace(ends_at="2026-12-21T12:00:00+09:00"))
    assert not WHOLE_DAYS.same_as(WHOLE_DAYS._replace(all_day=False))
