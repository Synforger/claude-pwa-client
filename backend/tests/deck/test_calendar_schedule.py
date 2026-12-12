"""When the calendars are read: the timer's hours, the read on opening the screen, and the range of a full read."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.deck.rules.calendar_schedule import (FULL_SYNC_DAYS_AFTER, FULL_SYNC_DAYS_BEFORE, FULL_SYNC_MAX_AGE,
                                                  full_sync_range, is_full_sync_due, is_refresh_on_open_due, is_sync_due)

JST = timezone(timedelta(hours=9))
MONDAY = datetime(2026, 12, 14, tzinfo=JST)
SATURDAY = datetime(2026, 12, 12, tzinfo=JST)


def at(day: datetime, hour: int, minute: int = 0) -> datetime:
    return day.replace(hour=hour, minute=minute)


def test_a_book_never_read_is_read_at_the_first_look_whatever_the_hour() -> None:
    assert all(is_sync_due(at(day, hour), None) for day in (MONDAY, SATURDAY) for hour in (0, 3, 12, 23))


def test_on_a_weekday_from_seven_to_twenty_three_a_read_is_due_every_half_hour() -> None:
    last = at(MONDAY, 10, 0)
    assert not is_sync_due(at(MONDAY, 10, 29), last)
    assert is_sync_due(at(MONDAY, 10, 30), last)
    assert is_sync_due(at(MONDAY, 22, 59), at(MONDAY, 22, 20))
    assert not is_sync_due(at(MONDAY, 23, 0), at(MONDAY, 22, 20))


def test_on_a_weekday_from_five_to_seven_one_read_is_due_and_after_it_none() -> None:
    assert is_sync_due(at(MONDAY, 5, 0), at(MONDAY - timedelta(days=3), 21, 0))
    assert not is_sync_due(at(MONDAY, 6, 59), at(MONDAY, 5, 0))
    assert not is_sync_due(at(MONDAY, 6, 59), at(MONDAY, 5, 1))
    assert is_sync_due(at(MONDAY, 7, 0), at(MONDAY, 5, 1))


def test_on_a_weekday_night_no_read_is_due() -> None:
    assert not is_sync_due(at(MONDAY, 4, 59), at(MONDAY - timedelta(days=1), 12, 0))
    assert not is_sync_due(at(MONDAY, 23, 30), at(MONDAY, 10, 0))


def test_on_a_weekend_a_read_is_due_every_three_hours_at_any_hour() -> None:
    last = at(SATURDAY, 1, 0)
    assert not is_sync_due(at(SATURDAY, 3, 59), last)
    assert is_sync_due(at(SATURDAY, 4, 0), last)
    sunday = SATURDAY + timedelta(days=1)
    assert is_sync_due(at(sunday, 12, 0), at(sunday, 9, 0))
    assert not is_sync_due(at(sunday, 11, 59), at(sunday, 9, 0))


def test_opening_the_screen_reads_again_when_the_last_try_is_ten_minutes_old_or_there_is_none() -> None:
    now = at(MONDAY, 12, 0)
    assert is_refresh_on_open_due(now, None)
    assert not is_refresh_on_open_due(now, now - timedelta(minutes=9, seconds=59))
    assert is_refresh_on_open_due(now, now - timedelta(minutes=10))


def test_the_full_read_covers_from_thirty_days_before_today_to_one_hundred_and_eighty_days_after() -> None:
    time_min, time_max = full_sync_range(at(MONDAY, 15, 30))
    assert (FULL_SYNC_DAYS_BEFORE, FULL_SYNC_DAYS_AFTER) == (30, 180)
    assert datetime.fromisoformat(time_min) == datetime(2026, 11, 14, tzinfo=JST)
    assert datetime.fromisoformat(time_max) == datetime(2027, 6, 12, tzinfo=JST)


def test_a_calendar_is_read_in_full_again_once_its_last_full_read_is_old() -> None:
    now = at(MONDAY, 12, 0)
    assert is_full_sync_due(now, None)
    assert not is_full_sync_due(now, now - FULL_SYNC_MAX_AGE + timedelta(seconds=1))
    assert is_full_sync_due(now, now - FULL_SYNC_MAX_AGE)
