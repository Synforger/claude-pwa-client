"""What the conversations of one account cost on this machine within a span of time, summed from the account's
conversation records and the table of model prices. The answer holds sums and counts only: no text, title, path or
session id. Called by `routes/usage_cost.py`, for this machine's own answer and for the one another machine asks.

A record is counted by itself: an answer written twice in one file counts once, and an answer two files hold (= a
forked or resumed conversation copies lines) counts in both. `record_cost.spent` counts the work of one ticket and
reads such a copy once, so the two are not one function.
"""
from __future__ import annotations

import glob
import json
import logging
import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime

from backend._common import config as _config
from backend.usage.model_cost import TOKEN_FIELDS, answer_cost

logger = logging.getLogger(__name__)

#: The decimals a sum of USD is answered with
USD_DECIMALS = 4


@dataclass
class _Sums:
    """What some conversation records hold within the span."""

    sessions: int = 0
    answers: int = 0
    usd: float = 0.0
    unpriced_tokens: int = 0
    usd_by_model: dict[str, float] = field(default_factory=dict)

    def add(self, other: _Sums) -> None:
        self.sessions += other.sessions
        self.answers += other.answers
        self.usd += other.usd
        self.unpriced_tokens += other.unpriced_tokens
        for model, usd in other.usd_by_model.items():
            self.usd_by_model[model] = self.usd_by_model.get(model, 0.0) + usd


def account_cost(account: str, since: int, until: int, prices: dict) -> dict:
    """What the answers of `account` from `since` up to, not including, `until` (epoch seconds) cost.

    → `{"account", "since", "until", "usd", "sessions", "answers", "unpriced_tokens", "usd_by_model", "shared_with"}`.
    `sessions` is the records with at least one answer in the span, `unpriced_tokens` the tokens of the answers whose
    model `prices` does not hold (their USD is in no sum), and `shared_with` the other accounts that write their records
    into the same folder, so that these sums are theirs too.
    """
    folder = _config.projects_dir_for_account(account)
    total = _Sums()
    for path in _records(str(folder), since):
        total.add(_record_sums(path, since, until, prices))
    return {"account": account, "since": since, "until": until,
            "usd": round(total.usd, USD_DECIMALS), "sessions": total.sessions, "answers": total.answers,
            "unpriced_tokens": total.unpriced_tokens,
            "usd_by_model": {model: round(usd, USD_DECIMALS) for model, usd in sorted(total.usd_by_model.items())},
            "shared_with": [name for name in _config.accounts_sharing(folder) if name != account]}


def _records(folder: str, since: int) -> Iterator[str]:
    """The records under `folder` written to at `since` or later, each file once however many paths lead to it."""
    seen: set[str] = set()
    for path in sorted(glob.glob(os.path.join(glob.escape(folder), "*", "*.jsonl"))):
        real = os.path.realpath(path)
        if real in seen:
            continue
        try:
            written_at = os.path.getmtime(path)
        except OSError:
            continue
        if written_at < since:
            continue
        seen.add(real)
        yield path


def _record_sums(path: str, since: int, until: int, prices: dict) -> _Sums:
    """The sums of one record. A record that cannot be read to its end gives nothing."""
    sums = _Sums()
    counted: set[object] = set()
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if '"assistant"' not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(row, dict) or row.get("type") != "assistant":
                    continue
                message = row.get("message") if isinstance(row.get("message"), dict) else {}
                if message.get("id") in counted:
                    continue
                at = _epoch(row.get("timestamp"))
                if at is None or not since <= at < until:
                    continue
                counted.add(message.get("id"))
                usage = message.get("usage") if isinstance(message.get("usage"), dict) else {}
                model = str(message.get("model") or "")
                usd = answer_cost(usage, model, prices)
                if usd is None:
                    sums.unpriced_tokens += sum(int(usage.get(name) or 0) for name in TOKEN_FIELDS)
                elif usd:
                    sums.usd += usd
                    sums.usd_by_model[model] = sums.usd_by_model.get(model, 0.0) + usd
    except OSError:
        logger.info("record not read for cost: %s", path, exc_info=True)
        return _Sums()
    sums.answers = len(counted)
    sums.sessions = 1 if counted else 0
    return sums


def _epoch(stamp: object) -> float | None:
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None
