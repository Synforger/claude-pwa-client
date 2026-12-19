"""Fills the notebook of the test backend with the events of one week whose titles the week's grid has to show whole
(`scenarios/_golden/deck-week-titles.spec.js`, through `helpers/deck-sample.js`).

    python load_week_titles_deck_sample.py <notebook file>

Every title is made up and runs to 30 full-width characters, ending with the mark `【終】`, so that a title that is cut shows no mark. Today holds a long event of two hours, a long event of 30 minutes (a box
one line high), two long events at the same time, an event with a short title and a long one over the whole day; the days beside today (inside the same Monday-to-Sunday week) hold a long one each.
A notebook that already has events is left as it is.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import calendar_service  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402

TITLE_LENGTH = 30
LONG_SEEDS = ("読めるはずの長い予定の題名", "二つが同じ時刻に重なる題名", "三十分だけの短い枠の長い題名", "前の日にある長い予定の題名", "次の日にある長い予定の題名", "一日中ある長い予定の題名")
SHORT_TITLE = "短い題"
# The last characters of a long title: a title that is whole shows them.
END_MARK = "【終】"

# What each event is: the title, the hour it starts at (on the local day), its length in minutes and its day (0 today; BEFORE and AFTER are days of the same week beside it).
BEFORE = "before"
AFTER = "after"
LONG_TIMES = (
    (LONG_SEEDS[0], 9, 120, 0),
    (LONG_SEEDS[2], 12, 30, 0),
    (LONG_SEEDS[1] + "あ", 14, 60, 0),
    (LONG_SEEDS[1] + "い", 14, 60, 0),
    (SHORT_TITLE, 16, 60, 0),
    (LONG_SEEDS[3], 10, 60, BEFORE),
    (LONG_SEEDS[4], 11, 60, AFTER),
)


def _long(seed: str) -> str:
    return seed if seed == SHORT_TITLE else (seed * 3)[:TITLE_LENGTH - len(END_MARK)] + END_MARK


def _day_offset(day: int | str, weekday: int) -> int:
    """How many days from today an event stands: the day before and the day after are the neighbours that are in the week (Monday to Sunday) of `weekday`."""
    if day == BEFORE:
        return -1 if weekday > 0 else 2
    if day == AFTER:
        return 1 if weekday < 6 else -2
    return int(day)


def build_week_titles_sample(database: DeckDatabase) -> None:
    """Add the events of the module docstring around today."""
    today = datetime.now(timezone.utc).astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    for seed, hour, minutes, day in LONG_TIMES:
        start = today + timedelta(days=_day_offset(day, today.weekday()), hours=hour)
        calendar_service.add_deck_entry(database, title=_long(seed), starts_at=start.isoformat(), ends_at=(start + timedelta(minutes=minutes)).isoformat())
    first = date.today()
    calendar_service.add_deck_entry(database, title=_long(LONG_SEEDS[5]), starts_at=first.isoformat(), ends_at=(first + timedelta(days=1)).isoformat(), all_day=True)


def main(argv: list[str]) -> int:
    """Fill the notebook file named in `argv` when it has no event yet."""
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        window_start = datetime.now(timezone.utc).astimezone() - timedelta(days=3)
        if not calendar_service.list_entries(database, window_start, window_start + timedelta(days=7)):
            build_week_titles_sample(database)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
