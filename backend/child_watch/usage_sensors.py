"""Reads what the consumption watch needs about a child tab: which tabs it counts, the conversation records of a child, what
their answers cost and what that is in % of one 7-day window of the child's account. Blocking (files); callers on the event
loop run it in a thread, one reader at a time.

A child's consumption is the USD of every answer in all its conversation records (`jsonl/head_records.py`, the records
Deck's actuals count too), each answer once, counted as `usage/record_cost.py` counts it, divided by the USD that make 1%
of the window of the child's home account (`usage_yardstick`). A record is read only from where the last look stopped:
one that did not change is not opened, one that grew is read from its old end, one that got smaller is read again from
its start (the same shortcut as `sleep/sleep_sensors.py record_facts_of`). The memory is only a shortcut: after a restart
of the backend every record is read once from its start.

Used by `watch_patrol.py`.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from backend._common import config
from backend._common.state import SessionDef, sessions_meta
from backend.deck.store.scale import Scale
from backend.jsonl import tab_records
from backend.jsonl.head_records import head_records
from backend.usage import record_cost

logger = logging.getLogger(__name__)

# A record is read in pieces of this size, so that a record of hundreds of megabytes never sits in memory whole.
READ_CHUNK_BYTES = 4 * 1024 * 1024

# Why a child's consumption could not be counted (= the reason of the log line, told once for each child and reason).
NO_RECORD = "no_record"
NO_PRICE_TABLE = "no_price_table"
NO_YARDSTICK = "no_yardstick"


@dataclass
class _Scan:
    """What was read of one record so far: how big it was and when it was written at the last look (= it is not opened
    again while both are the same), how many bytes were read, the answers read (message id → USD, None = the model has
    no price) and the models counted at another's price (model → that one). An id the record holds twice keeps its first
    row, as `record_cost.spent` counts it."""

    size: int = 0
    mtime_ns: int = 0
    offset: int = 0
    answers: dict[object, float | None] = field(default_factory=dict)
    substituted: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class UsageLook:
    """A child's consumption: `pct` of one 7-day window of its account, how many of its answers have no price (= they
    are not in `pct`), and the models that are in `pct` at another's price (model → that one)."""

    pct: float
    unpriced: int
    substituted: dict[str, str] = field(default_factory=dict)


@dataclass
class UsageTick:
    """What one round of looks shares: the records noted for every tab (read once, a child's are taken from it), the table
    of prices and the scales of the accounts met so far."""

    noted: dict[str, list[Path]]
    prices: dict | None
    scales: dict[str, Scale] = field(default_factory=dict)


# Per record path: what was read of it. Per child id: the paths of its records, so that a child that is gone takes its
# records' memory with it. Per (child id, reason): the reasons already logged.
_scans: dict[str, _Scan] = {}
_paths_of: dict[str, set[str]] = {}
_logged: set[tuple[str, str]] = set()


def begin_tick() -> UsageTick:
    """Read what the looks of one round share. Blocking."""
    return UsageTick(noted=tab_records.of_every_tab(), prices=record_cost.load_prices(config.MODEL_PRICES_PATH))


def forget_gone() -> None:
    """Drop the memory of the children that are no tab any more."""
    for child in set(_paths_of) - set(sessions_meta):
        for path in _paths_of.pop(child):
            _scans.pop(path, None)
    for key in {key for key in _logged if key[0] not in sessions_meta}:
        _logged.discard(key)


def is_counted(meta: SessionDef) -> bool:
    """Whether the tab is a child whose consumption is looked at: a child (a fork copies its original's rows, so counting
    one would tell a false use) of a tab that exists (a child whose parent closed first has nobody to tell)."""
    return meta.child and meta.parent_id in sessions_meta


def home_account(meta: SessionDef) -> str | None:
    """The account the child belongs to: the one it was moved away from while the fallback runs it elsewhere (the scale
    of its use does not change with where it runs), else its own, else the default account."""
    return meta.fallback_from or meta.account_id or config.default_account_id()


def look_at_usage(meta: SessionDef, tick: UsageTick) -> UsageLook | None:
    """The child's consumption, None when it cannot be counted: it has no record, there is no table of prices or the
    yardstick does not give its account's scale (each logged once, never filled in with a guess). Call it for a tab
    `is_counted` accepts. Blocking."""
    records = head_records(meta.id, tick.noted.get(meta.id, []))
    if not records:
        _log_once(meta, NO_RECORD, "it has no conversation record")
        return None
    if tick.prices is None:
        _log_once(meta, NO_PRICE_TABLE, f"model_prices cannot be read: {config.MODEL_PRICES_PATH or '(not set)'}")
        return None
    account = home_account(meta)
    scale = tick.scales.get(account or "")
    if scale is None:
        yardstick = record_cost.load_usd_per_percent(config.USAGE_YARDSTICK_PATH, account or "")
        scale = tick.scales[account or ""] = Scale(account, yardstick, config.USAGE_YARDSTICK_PATH)
    scans = _scans_of(meta.id, records, tick.prices)
    usd, unpriced = _usd_of(scans)
    pct = scale.pct_of(usd)
    if pct is None:
        _log_once(meta, NO_YARDSTICK, scale.lacks())
        return None
    substituted = {model: stood_in for scan in scans for model, stood_in in sorted(scan.substituted.items())}
    return UsageLook(pct=pct, unpriced=unpriced, substituted=substituted)


def _log_once(meta: SessionDef, reason: str, detail: str) -> None:
    if (meta.id, reason) not in _logged:
        _logged.add((meta.id, reason))
        logger.info("child usage: session=%s not counted (%s): %s", meta.id, reason, detail)


def _scans_of(child: str, records: list[Path], prices: dict) -> list[_Scan]:
    """The scans of the child's records, each brought up to the end of its record. A record that cannot be read is left
    out of the count and logged."""
    paths = {str(record) for record in records}
    for dropped in _paths_of.get(child, set()) - paths:
        _scans.pop(dropped, None)
    _paths_of[child] = paths
    scans: list[_Scan] = []
    for record in records:
        try:
            scans.append(_scan(record, prices))
        except OSError:
            logger.info("child usage: session=%s a record could not be read: %s", child, record, exc_info=True)
    return scans


def _scan(record: Path, prices: dict) -> _Scan:
    stat = record.stat()
    scan = _scans.setdefault(str(record), _Scan())
    if (scan.size, scan.mtime_ns) == (stat.st_size, stat.st_mtime_ns):
        return scan
    if stat.st_size < scan.offset:
        scan.offset, scan.answers, scan.substituted = 0, {}, {}
    read_bytes, carry = 0, b""
    with record.open("rb") as handle:
        handle.seek(scan.offset)
        while chunk := handle.read(READ_CHUNK_BYTES):
            read_bytes += len(chunk)
            data = carry + chunk
            cut = data.rfind(b"\n") + 1          # a last line without a newline is still being written
            for raw in data[:cut].split(b"\n"):
                answer = record_cost.answer_of(raw.decode("utf-8", errors="replace"), prices) if raw else None
                if answer is not None:
                    scan.answers.setdefault(answer.id, answer.cost)
                    if answer.substitute is not None:
                        scan.substituted[answer.model] = answer.substitute
            carry = data[cut:]
    scan.offset += read_bytes - len(carry)
    scan.size, scan.mtime_ns = stat.st_size, stat.st_mtime_ns
    return scan


def _usd_of(scans: list[_Scan]) -> tuple[float, int]:
    """The USD of the answers of the scans (in the order of the records), and how many have no price. An answer two
    records hold is counted once, in the first."""
    seen: set[object] = set()
    usd, unpriced = 0.0, 0
    for scan in scans:
        for answer_id, cost in scan.answers.items():
            if answer_id in seen:
                continue
            seen.add(answer_id)
            if cost is None:
                unpriced += 1
            else:
                usd += cost
    return usd, unpriced
