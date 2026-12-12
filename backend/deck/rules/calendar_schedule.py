"""When Deck reads its calendars, and what range the first full read covers. Pure: the time is given. Used by
`calendar_loop.py`, `calendar_door.py` and `service/calendar_sync_service.py`.

The timer asks `is_sync_due` often, with the time of the book's last try: on a weekday from 7:00 to 23:00 a read is due every
half hour, from 5:00 to 7:00 once, and on a weekend every three hours. Opening the screen reads once more when the last try is
older than `OPEN_REFRESH_AFTER`. A read by change gets nothing past the range of the full read before it, so a full read is
made again once it is `FULL_SYNC_MAX_AGE` old: the range then keeps at least `FULL_SYNC_DAYS_AFTER - FULL_SYNC_MAX_AGE` days
ahead.
"""
from __future__ import annotations

from datetime import datetime, timedelta

FULL_SYNC_DAYS_BEFORE = 30
FULL_SYNC_DAYS_AFTER = 180
FULL_SYNC_MAX_AGE = timedelta(days=30)

WEEKDAYS_COUNT = 5
WEEKDAY_EARLY_FROM_HOUR = 5
WEEKDAY_FROM_HOUR = 7
WEEKDAY_UNTIL_HOUR = 23
WEEKDAY_INTERVAL = timedelta(minutes=30)
WEEKEND_INTERVAL = timedelta(hours=3)
OPEN_REFRESH_AFTER = timedelta(minutes=10)


def is_sync_due(now: datetime, last_tried: datetime | None) -> bool:
    """Whether the timer reads the calendars of a book now. `now` is in the time zone of the machine."""
    if last_tried is None:
        return True
    if now.weekday() >= WEEKDAYS_COUNT:
        return now - last_tried >= WEEKEND_INTERVAL
    if WEEKDAY_FROM_HOUR <= now.hour < WEEKDAY_UNTIL_HOUR:
        return now - last_tried >= WEEKDAY_INTERVAL
    if WEEKDAY_EARLY_FROM_HOUR <= now.hour < WEEKDAY_FROM_HOUR:
        return last_tried < now.replace(hour=WEEKDAY_EARLY_FROM_HOUR, minute=0, second=0, microsecond=0)
    return False


def is_refresh_on_open_due(now: datetime, last_tried: datetime | None) -> bool:
    """Whether opening the screen reads the calendars of a book first."""
    return last_tried is None or now - last_tried >= OPEN_REFRESH_AFTER


def full_sync_range(now: datetime) -> tuple[str, str]:
    """The times (with their offsets) a full read covers: from `FULL_SYNC_DAYS_BEFORE` days before today to
    `FULL_SYNC_DAYS_AFTER` days after it."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return (today - timedelta(days=FULL_SYNC_DAYS_BEFORE)).isoformat(), (today + timedelta(days=FULL_SYNC_DAYS_AFTER)).isoformat()


def is_full_sync_due(now: datetime, full_synced_at: datetime | None) -> bool:
    """Whether a calendar is read in full again, though it has a token."""
    return full_synced_at is None or now - full_synced_at >= FULL_SYNC_MAX_AGE
