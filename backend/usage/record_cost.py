"""Reads what the cost of a tab's work is made of: the answers in its conversation records within spans of time, the table
of model prices (the file `model_prices` names, TOML) and the measure of the official usage window (the file
`usage_yardstick` names: a JSON object `{"<account id>:…": <USD that make 1% of the account's 7-day window>}`). A file that
is not set or cannot be read gives nothing, never a guess. Called by `tickets/ticket_tally_write.py`.
"""
from __future__ import annotations

import json
import logging
import tomllib
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from backend.usage.model_cost import answer_cost

logger = logging.getLogger(__name__)


def load_prices(path: str) -> dict | None:
    """The table of prices, or None when `path` is empty or cannot be read as one."""
    if not path:
        return None
    try:
        table = tomllib.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("model_prices cannot be read: %s", path, exc_info=True)
        return None
    return table if isinstance(table.get("models"), dict) else None


def load_usd_per_percent(path: str, account: str) -> float | None:
    """How many USD make 1% of the account's 7-day window, or None when it is not known."""
    if not path or not account:
        return None
    try:
        measures = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
        found = [value for key, value in measures.items() if key.split(":", 1)[0] == account]
    except (OSError, ValueError, AttributeError):
        return None
    value = found[-1] if found else None
    return float(value) if isinstance(value, (int, float)) and value > 0 else None


def _moment(stamp: object) -> datetime | None:
    try:
        moment = datetime.fromisoformat(str(stamp))
    except ValueError:
        return None
    return moment if moment.tzinfo else None


def spent(records: Iterable[Path], spans: list[tuple[datetime, datetime]], prices: dict) -> tuple[float, int]:
    """The USD of the answers the records hold within any of `spans`, and how many answers have no price. An answer is
    counted once even when two records hold it (= a resumed or forked conversation copies lines)."""
    seen: set[str] = set()
    usd, unpriced = 0.0, 0
    for record in records:
        try:
            with record.open(encoding="utf-8") as handle:
                for line in handle:
                    if '"assistant"' not in line:
                        continue
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    message = row.get("message")
                    if row.get("type") != "assistant" or not isinstance(message, dict) or message.get("id") in seen:
                        continue
                    at = _moment(row.get("timestamp"))
                    if at is None or not any(start <= at < end for start, end in spans):
                        continue
                    seen.add(message.get("id"))
                    cost = answer_cost(message.get("usage") or {}, str(message.get("model") or ""), prices)
                    if cost is None:
                        unpriced += 1
                    else:
                        usd += cost
        except OSError:
            logger.info("record not read for cost: %s", record, exc_info=True)
    return usd, unpriced
