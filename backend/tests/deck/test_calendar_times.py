"""Which entries fall in a range, and what range a request may ask for."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.deck.rules.calendar_times import MAX_RANGE, overlaps, parse_range, span_of

JST = timezone(timedelta(hours=9))
FROM, TO = "2026-12-14T00:00:00+09:00", "2026-12-28T00:00:00+09:00"


def window(start: str = FROM, end: str = TO) -> tuple[datetime, datetime]:
    return datetime.fromisoformat(start), datetime.fromisoformat(end)


def test_a_range_needs_offsets_and_must_be_neither_empty_nor_longer_than_the_most() -> None:
    assert parse_range(FROM, TO) == window()
    assert parse_range("2026-12-14T00:00:00", TO) is None
    assert parse_range(FROM, "not a time") is None
    assert parse_range(FROM, FROM) is None and parse_range(TO, FROM) is None
    assert parse_range(FROM, (window()[0] + MAX_RANGE).isoformat()) is not None
    assert parse_range(FROM, (window()[0] + MAX_RANGE + timedelta(seconds=1)).isoformat()) is None


def utc_seconds(year: int, month: int, day: int, hour: int = 0) -> int:
    return int(datetime(year, month, day, hour, tzinfo=timezone.utc).timestamp())


def test_the_span_of_an_entry_is_its_start_and_end_in_seconds_whatever_the_offset() -> None:
    one_to_two_utc = (utc_seconds(2026, 12, 15, 1), utc_seconds(2026, 12, 15, 2))
    assert span_of("2026-12-15T10:00:00+09:00", "2026-12-15T11:00:00+09:00", False) == one_to_two_utc
    assert span_of("2026-12-15T01:00:00+00:00", "2026-12-15T02:00:00+00:00", False) == one_to_two_utc
    assert span_of("2026-12-15", "2026-12-16", True) == (utc_seconds(2026, 12, 15), utc_seconds(2026, 12, 16))
    assert span_of("nonsense", "2026-12-16", True) is None
    assert span_of("2026-12-15T10:00:00+09:00", "", False) is None


def test_a_timed_entry_counts_when_it_reaches_into_the_window_and_not_when_it_only_touches_it() -> None:
    inside = ("2026-12-15T10:00:00+09:00", "2026-12-15T11:00:00+09:00")
    assert overlaps(*inside, False, *window())
    assert overlaps("2026-12-13T23:00:00+09:00", "2026-12-14T00:30:00+09:00", False, *window())
    assert not overlaps("2026-12-13T23:00:00+09:00", "2026-12-14T00:00:00+09:00", False, *window())
    assert not overlaps("2026-12-28T00:00:00+09:00", "2026-12-28T01:00:00+09:00", False, *window())
    assert overlaps("2026-12-14T20:00:00+00:00", "2026-12-14T21:00:00+00:00", False, *window())


def test_an_entry_of_whole_days_counts_by_the_dates_the_window_touches() -> None:
    assert overlaps("2026-12-14", "2026-12-15", True, *window())
    assert overlaps("2026-12-27", "2026-12-28", True, *window())
    assert not overlaps("2026-12-13", "2026-12-14", True, *window())
    assert not overlaps("2026-12-28", "2026-12-29", True, *window())
    assert overlaps("2026-12-28", "2026-12-29", True, *window(end="2026-12-28T09:00:00+09:00"))
    assert not overlaps("bad", "2026-12-29", True, *window())
