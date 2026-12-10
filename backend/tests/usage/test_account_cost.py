"""What an account's conversations cost within a span (`usage/account_cost.py`): which answers are counted."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import pytest

from backend.tests.limit_samples import use_accounts
from backend.usage.account_cost import account_cost

SINCE = 1_796_000_000
UNTIL = SINCE + 1000
#: 1 USD for a million input tokens, so that a sum reads as the tokens counted
PRICES = {"cache_write": {}, "models": {"model-a": {"input": 1.0, "output": 1.0, "cache_read": 1.0},
                                        "model-b": {"input": 2.0, "output": 2.0, "cache_read": 2.0}}}
MILLION = 1_000_000


def _answer(identifier: str, at: float = SINCE + 1, model: str = "model-a", tokens: int = MILLION) -> dict:
    stamp = datetime.fromtimestamp(at, timezone.utc).isoformat().replace("+00:00", "Z")
    return {"type": "assistant", "timestamp": stamp,
            "message": {"id": identifier, "model": model, "usage": {"input_tokens": tokens}}}


def _record(folder, name: str, rows: list, written_at: float = SINCE + 10):
    path = folder / "-Users-someone-work" / f"{name}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join((row if isinstance(row, str) else json.dumps(row)) + "\n" for row in rows), encoding="utf-8")
    os.utime(path, (written_at, written_at))
    return path


@pytest.fixture
def records(tmp_path, monkeypatch):
    """The records folder of the account `work`; `other` keeps its own."""
    use_accounts(monkeypatch, {name: {"env": {"CLAUDE_CONFIG_DIR": str(tmp_path / name)}} for name in ("work", "other")})
    folder = tmp_path / "work" / "projects"
    folder.mkdir(parents=True)
    (tmp_path / "other" / "projects").mkdir(parents=True)
    return folder


def _cost():
    return account_cost("work", SINCE, UNTIL, PRICES)


def test_the_answers_of_every_record_are_summed_by_model(records):
    _record(records, "one", [_answer("a"), _answer("b", model="model-b")])
    _record(records, "two", [_answer("c")])
    assert _cost() == {"account": "work", "since": SINCE, "until": UNTIL, "usd": 4.0, "sessions": 2, "answers": 3,
                       "unpriced_tokens": 0, "usd_by_model": {"model-a": 2.0, "model-b": 2.0}, "shared_with": []}


def test_an_answer_written_twice_in_one_record_counts_once_and_in_each_record_that_holds_it(records):
    _record(records, "one", [_answer("a"), _answer("a")])
    _record(records, "forked", [_answer("a")])
    assert (_cost()["usd"], _cost()["answers"], _cost()["sessions"]) == (2.0, 2, 2)


def test_the_span_takes_its_start_and_leaves_its_end(records):
    _record(records, "one", [_answer("before", SINCE - 1), _answer("start", SINCE), _answer("last", UNTIL - 1),
                             _answer("end", UNTIL)])
    assert (_cost()["usd"], _cost()["answers"]) == (2.0, 2)


def test_a_record_not_written_since_the_start_is_not_read(records):
    _record(records, "old", [_answer("a")], written_at=SINCE - 1)
    assert (_cost()["usd"], _cost()["sessions"]) == (0.0, 0)


def test_the_tokens_of_a_model_without_a_price_are_counted_apart(records):
    _record(records, "one", [_answer("a"), _answer("b", model="model-new", tokens=700)])
    assert (_cost()["usd"], _cost()["unpriced_tokens"], _cost()["answers"]) == (1.0, 700, 2)


def test_lines_that_are_no_answer_are_passed_over(records):
    _record(records, "one", [{"type": "user", "message": {"id": "u"}}, '{"type": "assistant", cut', '["assistant"]',
                             {**_answer("no-time"), "timestamp": None}, _answer("a")])
    _record(records, "silent", [{"type": "user", "message": {"content": "assistant"}}])
    assert (_cost()["answers"], _cost()["sessions"]) == (1, 1)


def test_a_file_two_paths_lead_to_is_read_once(records):
    path = _record(records, "one", [_answer("a")])
    (path.parent / "linked.jsonl").symlink_to(path)
    assert (_cost()["usd"], _cost()["sessions"]) == (1.0, 1)


def test_accounts_that_share_the_records_folder_are_named(records, tmp_path):
    _record(records, "one", [_answer("a")])
    (tmp_path / "other" / "projects").rmdir()
    (tmp_path / "other" / "projects").symlink_to(records)
    assert (_cost()["usd"], _cost()["shared_with"]) == (1.0, ["other"])
