"""The table of accounts by tier (`tier_accounts` of `config.json`): the account the tab of a tier belongs to, and the
account its child tabs start on.

    "tier_accounts": {
      "default": { "parent": "personal", "child": "personal" },
      "tiers": { "<mark>": { "label": "Company", "parent": "work", "child": "personal" } }
    }

A row is keyed by the mark of its tier (`tier_mark`), so that the path of a tier is written in no setting, answer or
log; `label` is the name the operator knows the row by. A row covers its tier and the tiers in its folder, and the
longest one wins. A tier no row covers takes `default`. Without a `default`, a tab stays on the account it has and a
child starts on the default account. A row (or a `default`) that does not name accounts of the configuration is left
out; `problems` says why, and the settings doors refuse to write one.

Reads the configuration in `read_table`; everything else is pure. Used by `tier_accounts.py` and by the settings screen's
backend (`settings/`).
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from typing import TypeVar

import backend._common.config as config

#: How much of the sha256 of a tier's path names its row
MARK_LENGTH = 12
MARK = re.compile(rf"^[0-9a-f]{{{MARK_LENGTH}}}$")
#: The fields of `default` and of a row that name an account
ACCOUNT_FIELDS = ("parent", "child")
Row = TypeVar("Row")


@dataclass(frozen=True)
class TierAccounts:
    """The accounts of one tier. `parent` is None when its tabs stay where they are; `label` is None for `default`."""

    parent: str | None
    child: str | None
    label: str | None = None


@dataclass(frozen=True)
class TierTable:
    """The usable table: `default`, and the rows by mark."""

    default: TierAccounts
    rows: dict[str, TierAccounts] = field(default_factory=dict)

    def for_tier(self, tier: str | None) -> TierAccounts:
        """The accounts of `tier`: the row of the longest folder that holds it, else `default` (also for a tier that is
        not known)."""
        row = row_of_tier(self.rows, tier)
        return self.default if row is None else row


def tier_mark(tier: str) -> str:
    """The key of a tier's row: the first hex digits of the sha256 of the tier's path."""
    return hashlib.sha256(tier.encode("utf-8")).hexdigest()[:MARK_LENGTH]


def tiers_holding(tier: str | None) -> list[str]:
    """`tier` and the tiers whose folder holds it, the nearest first (`tiers/P/tiers/S`, then `tiers/P`).
    `normal` is a tier of its own and holds no project."""
    if not tier:
        return []
    parts = tier.split("/")
    return [tier] + ["/".join(parts[:end]) for end in range(len(parts) - 2, 1, -2)]


def row_of_tier(rows: Mapping[str, Row], tier: str | None) -> Row | None:
    """The row of a table keyed by tier marks that covers `tier`: its own, else that of the nearest tier above it that
    has one; None when no row covers it."""
    marks = (tier_mark(holding) for holding in tiers_holding(tier))
    return next((rows[mark] for mark in marks if mark in rows), None)


def _entry_problem(entry: object, accounts: Collection[str], *, labelled: bool) -> str | None:
    """Why a row (`labelled`) or `default` cannot be used, None when it can. Names no tier."""
    if not isinstance(entry, dict):
        return "it is not an object"
    if labelled and not (isinstance(entry.get("label"), str) and entry["label"].strip()):
        return "it needs a `label`"
    for name in ACCOUNT_FIELDS:
        if entry.get(name) not in accounts:
            return f"`{name}` must be one of the accounts ({', '.join(sorted(accounts))}), got {entry.get(name)!r}"
    return None


def _accounts_of(settings: dict) -> Collection[str]:
    accounts = settings.get("accounts")
    return list(accounts) if isinstance(accounts, dict) and accounts else ["personal"]


def problems(settings: dict) -> list[str]:
    """One line for each part of the `tier_accounts` of `settings` that cannot be used."""
    table = settings.get("tier_accounts")
    if table is None:
        return []
    if not isinstance(table, dict):
        return ["tier_accounts: it is not an object"]
    accounts = _accounts_of(settings)
    found: list[str] = []
    if table.get("default") is not None and (why := _entry_problem(table["default"], accounts, labelled=False)):
        found.append(f"tier_accounts.default: {why}")
    rows = table.get("tiers")
    for key, row in (rows.items() if isinstance(rows, dict) else ()):
        # a key that is not a mark may be a tier's path, so it is not repeated
        name = f"tier_accounts.tiers.{key}" if MARK.match(str(key)) else "tier_accounts.tiers"
        if not MARK.match(str(key)):
            found.append(f"{name}: a row is keyed by the {MARK_LENGTH} hex digits of its tier's mark")
        elif why := _entry_problem(row, accounts, labelled=True):
            found.append(f"{name}: {why}")
    return found


def parse_table(settings: dict, default_account: str | None) -> TierTable:
    """The usable table of `settings`; `default_account` is where a child starts when nothing else names an account."""
    raw = settings.get("tier_accounts")
    raw = raw if isinstance(raw, dict) else {}
    accounts = _accounts_of(settings)
    entry = raw.get("default")
    if entry is not None and _entry_problem(entry, accounts, labelled=False) is None:
        default = TierAccounts(parent=entry["parent"], child=entry["child"])
    else:
        default = TierAccounts(parent=None, child=default_account)
    rows = raw.get("tiers")
    usable = {key: TierAccounts(parent=row["parent"], child=row["child"], label=row["label"])
              for key, row in (rows.items() if isinstance(rows, dict) else ())
              if MARK.match(str(key)) and _entry_problem(row, accounts, labelled=True) is None}
    return TierTable(default=default, rows=usable)


def read_table() -> TierTable:
    """The usable table of the client's configuration."""
    return parse_table(config.get_config(), config.default_account_id())
