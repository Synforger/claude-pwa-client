"""The outlook for each account: its 7-day window now (when it resets and what is left of it, from the usage the statusline
records), and what the rows due in that window are estimated at and have cost (`rules/outlook_window.py`). A window is
the seven days that end at the account's `seven_day_resets_at`. The % are dollars over the account's yardstick (dollars
that make 1% of the window, `usage_yardstick`), and none is given when the yardstick is not known. Reads only. Used by
`routes/deck.py` and `routes/deck_operator.py`.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Sequence

from backend._common import config as _config
from backend.accounts.tier_account_settings import TierTable, read_table
from backend.deck.doors.tier_id import split_tier_id
from backend.deck.rules.outlook_window import AccountFigures, Window, figures_by_account
from backend.deck.rules.totals import Amounts
from backend.deck.service import read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.usage.record_cost import load_usd_per_percent
from backend.usage.usage import latest_from_tail, read_all_rate_limits_tail

WINDOW_DAYS = 7


def read_outlook(books: Sequence[tuple[str, DeckDatabase]], today: date) -> dict[str, Any]:
    """The outlook over the rows of `books`: one entry for each account the table of accounts by tier names."""
    table = read_table()
    tail = read_all_rate_limits_tail()
    usage = {account: latest_from_tail(tail, account_id=account) for account in _accounts_of(table)}
    ends = {account: _end_of(row.get("seven_day_resets_at")) for account, row in usage.items()}
    windows = {account: Window((end - timedelta(days=WINDOW_DAYS)).astimezone().date(), end.astimezone().date())
               for account, end in ends.items() if end is not None}
    figures = {account: AccountFigures() for account in windows}
    for _name, database in books:
        for account, part in figures_by_account(read_service.list_items(database), windows,
                                                lambda tier: _accounts_of_tier(table, tier)).items():
            figures[account] = figures[account].plus(part)
    return {"ok": True, "today": today.isoformat(),
            "accounts": [_entry(account, ends.get(account), usage[account], figures.get(account, AccountFigures()))
                         for account in usage]}


def _accounts_of(table: TierTable) -> list[str]:
    """The accounts the table names (the default's, then each row's), once each, in that order."""
    names = [table.default.parent, table.default.child]
    for row in table.rows.values():
        names += [row.parent, row.child]
    return [name for name in dict.fromkeys(names) if name]


def _accounts_of_tier(table: TierTable, tier_id: str) -> tuple[str | None, str | None]:
    parts = split_tier_id(tier_id)
    row = table.for_tier(parts[1] if parts is not None else None)
    return row.parent, row.child


def _end_of(seconds: object) -> datetime | None:
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds <= 0:
        return None
    return datetime.fromtimestamp(seconds, tz=timezone.utc)


def _entry(account: str, end: datetime | None, usage: dict[str, Any], figures: AccountFigures) -> dict[str, Any]:
    used = usage.get("seven_day_pct")
    used_pct = float(used) if isinstance(used, (int, float)) and not isinstance(used, bool) else None
    per_pct = load_usd_per_percent(_config.USAGE_YARDSTICK_PATH, account)
    remaining = None if used_pct is None else max(0.0, 100.0 - used_pct)
    open_pct = _pct(figures.planned_open, per_pct)
    return {"account": account,
            "window_start": (end - timedelta(days=WINDOW_DAYS)).isoformat() if end is not None else None,
            "window_end": end.isoformat() if end is not None else None,
            "used_pct": used_pct, "remaining_pct": remaining, "usd_per_pct": per_pct,
            "planned": _amounts(figures.planned, per_pct), "planned_open": _amounts(figures.planned_open, per_pct),
            "actual": _amounts(figures.actual, per_pct), "rows": figures.rows,
            "over": None if open_pct is None or remaining is None else open_pct > remaining}


def _pct(amounts: Amounts, per_pct: float | None) -> float | None:
    return None if per_pct is None else (amounts.head_usd + amounts.children_usd) / per_pct


def _amounts(amounts: Amounts, per_pct: float | None) -> dict[str, float | None]:
    return {"head_usd": amounts.head_usd, "children_usd": amounts.children_usd, "hours": amounts.hours,
            "pct": _pct(amounts, per_pct)}
