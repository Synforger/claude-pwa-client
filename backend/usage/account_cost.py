"""What the conversations of one account cost on this machine within a span of time, summed from the conversation
records and the table of model prices. The answer holds sums and counts only: no text, title, path or session id.
Called by `routes/usage_cost.py`, for this machine's own answer and for the one another machine asks.

An answer counts once on this machine however many records hold a copy of it, and for the one account whose folder
holds the record `answer_home.counted_in` picks. So the records of every account are read, whichever is asked about.
`record_cost.spent` counts the work of one ticket from the records it is handed and asks nothing about accounts, so the
two are not one function.
"""
from __future__ import annotations

import glob
import json
import logging
import os
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from backend._common import config as _config
from backend.usage.answer_home import Record, counted_in
from backend.usage.model_cost import TOKEN_FIELDS, answer_cost, priced_as

logger = logging.getLogger(__name__)

#: The decimals a sum of USD is answered with
USD_DECIMALS = 4
RECORD_SUFFIX = ".jsonl"


@dataclass(frozen=True)
class _Answer:
    """One answer as a record holds it. `producer` is the session that made it: the row's `session_id`, which a copy
    keeps (the `sessionId` beside it is rewritten to the copy's own). "" in a row without it."""

    message_id: str
    at: float
    model: str
    usage: dict
    producer: str


def account_cost(account: str, since: int, until: int, prices: dict) -> dict:
    """What the answers of `account` from `since` up to, not including, `until` (epoch seconds) cost.

    → `{"account", "since", "until", "usd", "sessions", "answers", "unpriced_tokens", "usd_by_model", "shared_with",
    "substituted_models"}`.
    `sessions` is the records of the account with at least one answer in the span that is counted in them (a record
    holding only copies counted elsewhere is none), `unpriced_tokens` the tokens of the answers whose model `prices`
    does not hold (their USD is in no sum), and `shared_with` the other accounts that write their records into the same
    folder, so that these sums are theirs too. `substituted_models` names each model the table does not hold that was
    counted at another's price (`model_cost.priced_as`): its USD in `usd_by_model` is that price's.
    """
    folder = _config.projects_dir_for_account(account)
    # One name for each records folder, so that accounts whose folders are one folder through a link read as one
    names = {_config.entity_key(listed): str(listed) for listed in _config.CLAUDE_PROJECTS_DIRS}
    folder_of = {name: names.get(_config.entity_key(_config.projects_dir_for_account(name)), "")
                 for name in _config.ACCOUNTS}
    held = {record: _answers(record.path, since, until) for record in _records(since)}
    homes = _homes(held, folder_of)
    asked = names.get(_config.entity_key(folder))
    sessions = 0
    counted: list[_Answer] = []
    for record, answers in held.items():
        if record.folder != asked:
            continue
        own = [answer for answer in answers if homes.get(answer.message_id, record) == record]
        sessions += bool(own)
        counted += own
    usd, unpriced_tokens, usd_by_model = _priced(counted, prices)
    return {"account": account, "since": since, "until": until,
            "usd": round(usd, USD_DECIMALS), "sessions": sessions, "answers": len(counted),
            "unpriced_tokens": unpriced_tokens,
            "usd_by_model": {model: round(value, USD_DECIMALS) for model, value in sorted(usd_by_model.items())},
            "shared_with": [name for name in _config.accounts_sharing(folder) if name != account],
            "substituted_models": {model: stood_in for model in sorted(usd_by_model)
                                   if (stood_in := priced_as(model, prices)) != model}}


def _records(since: int) -> list[Record]:
    """The records of every account written to at `since` or later, each file once however many paths lead to it."""
    paths = sorted((path, str(folder)) for folder in _config.CLAUDE_PROJECTS_DIRS
                   for path in glob.glob(os.path.join(glob.escape(str(folder)), "*", "*" + RECORD_SUFFIX)))
    records: list[Record] = []
    seen: set[str] = set()
    for path, folder in paths:
        real = os.path.realpath(path)
        if real in seen:
            continue
        try:
            status = os.stat(path)
        except OSError:
            continue
        if status.st_mtime < since:
            continue
        seen.add(real)
        # Where the system does not keep when a file was made, the last write stands in for it
        born = getattr(status, "st_birthtime", status.st_mtime)
        records.append(Record(path, os.path.basename(path).removesuffix(RECORD_SUFFIX), folder, born))
    return records


def _answers(path: str, since: int, until: int) -> list[_Answer]:
    """The answers of one record within the span, each once. A record that cannot be read to its end gives none."""
    answers: dict[str, _Answer] = {}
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
                message_id = str(message.get("id") or "")
                if message_id in answers:
                    continue
                at = _epoch(row.get("timestamp"))
                if at is None or not since <= at < until:
                    continue
                usage = message.get("usage") if isinstance(message.get("usage"), dict) else {}
                answers[message_id] = _Answer(message_id, at, str(message.get("model") or ""), usage,
                                              str(row.get("session_id") or ""))
    except OSError:
        logger.info("record not read for cost: %s", path, exc_info=True)
        return []
    return list(answers.values())


def _homes(held: dict[Record, list[_Answer]], folder_of: dict[str, str]) -> dict[str, Record]:
    """The id of every answer that two records or more hold → the record it is counted in."""
    holders: dict[str, list[Record]] = defaultdict(list)
    copies: dict[str, _Answer] = {}
    for record, answers in held.items():
        for answer in answers:
            # Answers without an id cannot be told to be one, so each stays with its record
            if answer.message_id:
                holders[answer.message_id].append(record)
                copies[answer.message_id] = answer
    shared = {key: records for key, records in holders.items() if len(records) > 1}
    if not shared:
        return {}
    sessions = {record.session for records in shared.values() for record in records}
    places = _load_places(sessions | {copies[key].producer for key in shared}, folder_of)
    return {key: counted_in(records, copies[key].producer, copies[key].at, places) for key, records in shared.items()}


def _load_places(sessions: set[str], folder_of: dict[str, str]) -> dict[str, list[tuple[float, str]]]:
    """Where each of `sessions` was and when, from the usage-window log (`rate_limits_log`), as
    `answer_home.Places`. Without a log that can be read, nothing."""
    places: dict[str, list[tuple[float, str]]] = defaultdict(list)
    path = _config.RATE_LIMITS_LOG_PATH
    if not path:
        return places
    try:
        with open(os.path.expanduser(path), encoding="utf-8", errors="replace") as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                    session, account, at = row["session_id"], row["account_id"], float(row["timestamp"])
                    if session in sessions and account:
                        places[session].append((at, folder_of.get(account, "")))
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        logger.info("usage-window log not read for cost: %s", path, exc_info=True)
    for rows in places.values():
        rows.sort()
    return places


def _priced(answers: list[_Answer], prices: dict) -> tuple[float, int, dict[str, float]]:
    """The USD of `answers`, the tokens of those whose model has no price, and the USD by model."""
    usd, unpriced_tokens = 0.0, 0
    usd_by_model: dict[str, float] = {}
    for answer in answers:
        cost = answer_cost(answer.usage, answer.model, prices)
        if cost is None:
            unpriced_tokens += sum(int(answer.usage.get(name) or 0) for name in TOKEN_FIELDS)
        elif cost:
            usd += cost
            usd_by_model[answer.model] = usd_by_model.get(answer.model, 0.0) + cost
    return usd, unpriced_tokens, usd_by_model


def _epoch(stamp: object) -> float | None:
    try:
        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None
