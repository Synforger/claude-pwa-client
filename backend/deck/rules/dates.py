"""Reading and comparing the dates and times Deck keeps as text (`YYYY-MM-DD`, and ISO 8601 with an offset). Pure. Used by
the rules and by the writers of `service/`.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timezone

_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_date(text: str | None) -> date | None:
    """The date of `YYYY-MM-DD` text, or None when `text` is empty or is not that form."""
    if not text or not _DATE_PATTERN.match(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def is_valid_date(text: str | None) -> bool:
    return parse_date(text) is not None


def parse_time(text: str | None) -> datetime | None:
    """The moment of ISO 8601 text (a missing offset reads as UTC), or None when it is empty or does not parse."""
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)


def local_day(text: str | None) -> str | None:
    """The day, as `YYYY-MM-DD`, on this machine of the time `text`: the time moved to the machine's own zone, then its date (`2026-12-13T17:00:00+00:00`
    is `2026-12-14` in Japan). The one place that says which day a time is on, for the name of a tab's bundle and for the sittings of the changes. None
    when `text` is no time."""
    moment = parse_time(text)
    return None if moment is None else moment.astimezone().date().isoformat()


def format_time(moment: datetime) -> str:
    """The text Deck stores for a moment: UTC, to the second."""
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")
