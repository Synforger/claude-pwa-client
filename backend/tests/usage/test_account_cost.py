"""What an account's conversations cost within a span (`usage/account_cost.py`): which answers are counted, and for
which account when records of two accounts hold one answer."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import pytest

import backend._common.config as config_mod
from backend.tests.limit_samples import use_accounts
from backend.usage.account_cost import account_cost

SINCE = 1_796_000_000
UNTIL = SINCE + 1000
#: 1 USD for a million input tokens, so that a sum reads as the tokens counted
PRICES = {"cache_write": {}, "models": {"model-a": {"input": 1.0, "output": 1.0, "cache_read": 1.0},
                                        "model-b": {"input": 2.0, "output": 2.0, "cache_read": 2.0}}}
MILLION = 1_000_000


def _answer(identifier: str, at: float = SINCE + 1, model: str = "model-a", tokens: int = MILLION,
            by: str = "") -> dict:
    """An answer's row; `by` is the session that made it, which a copy of the row keeps."""
    stamp = datetime.fromtimestamp(at, timezone.utc).isoformat().replace("+00:00", "Z")
    return {"type": "assistant", "timestamp": stamp, **({"session_id": by} if by else {}),
            "message": {"id": identifier, "model": model, "usage": {"input_tokens": tokens}}}


def _record(folder, name: str, rows: list, written_at: float = SINCE + 10):
    path = folder / "-Users-someone-work" / f"{name}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join((row if isinstance(row, str) else json.dumps(row)) + "\n" for row in rows), encoding="utf-8")
    os.utime(path, (written_at, written_at))
    return path


@pytest.fixture
def records(tmp_path, monkeypatch):
    """The records folder of the account `work`. `personal` is the default account, under a home of the test."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    use_accounts(monkeypatch, {"work": {"env": {"CLAUDE_CONFIG_DIR": str(tmp_path / "work")}}, "personal": {"env": {}}})
    config_mod.get_config()["rate_limits_log"] = str(tmp_path / "rate-limits.jsonl")
    folder = tmp_path / "work" / "projects"
    folder.mkdir(parents=True)
    (tmp_path / "home" / ".claude" / "projects").mkdir(parents=True)
    return folder


@pytest.fixture
def personal(records, tmp_path):
    """The records folder of the account `personal`."""
    return tmp_path / "home" / ".claude" / "projects"


def _limit_rows(tmp_path, *rows: tuple[str, str, float]) -> None:
    """The usage-window log: one (session, account, time) for each row."""
    (tmp_path / "rate-limits.jsonl").write_text("".join(
        json.dumps({"session_id": session, "account_id": account, "timestamp": int(at)}) + "\n"
        for session, account, at in rows), encoding="utf-8")


def _cost(account: str = "work"):
    return account_cost(account, SINCE, UNTIL, PRICES)


def _answers_by_account() -> tuple[int, int]:
    return _cost("work")["answers"], _cost("personal")["answers"]


def test_the_answers_of_every_record_are_summed_by_model(records):
    _record(records, "one", [_answer("a"), _answer("b", model="model-b")])
    _record(records, "two", [_answer("c")])
    assert _cost() == {"account": "work", "since": SINCE, "until": UNTIL, "usd": 4.0, "sessions": 2, "answers": 3,
                       "unpriced_tokens": 0, "usd_by_model": {"model-a": 2.0, "model-b": 2.0}, "shared_with": [],
                       "substituted_models": {}}


def test_an_answer_written_twice_in_one_record_counts_once(records):
    _record(records, "one", [_answer("a"), _answer("a")])
    assert (_cost()["usd"], _cost()["answers"]) == (1.0, 1)


def test_a_conversation_two_accounts_hold_adds_up_to_one_between_them(records, personal):
    conversation = [_answer("a", by="first"), _answer("b", model="model-b", by="first")]
    _record(records, "first", conversation)
    _record(personal, "moved", conversation)
    work, own = _cost("work"), _cost("personal")
    assert (work["usd"] + own["usd"], work["answers"] + own["answers"]) == (3.0, 2)


@pytest.mark.parametrize("seconds_off, answers", [(60, (0, 1)), (-60, (0, 1)), (61, (1, 0))])
def test_a_shared_answer_goes_to_the_account_the_usage_log_has_the_conversation_on_then(
        records, personal, tmp_path, seconds_off, answers):
    """Work holds the original; the log has the conversation on `personal` within a minute of the answer, or not."""
    _record(records, "first", [_answer("a", SINCE + 100, by="first")])
    _record(personal, "moved", [_answer("a", SINCE + 100, by="first")])
    _limit_rows(tmp_path, ("moved", "personal", SINCE + 100 + seconds_off), ("stranger", "work", SINCE + 100))
    assert _answers_by_account() == answers


def test_the_nearest_row_of_the_usage_log_decides(records, personal, tmp_path):
    _record(records, "first", [_answer("a", SINCE + 100, by="first")])
    _record(personal, "moved", [_answer("a", SINCE + 100, by="first")])
    _limit_rows(tmp_path, ("first", "personal", SINCE + 70), ("moved", "work", SINCE + 110))
    assert _answers_by_account() == (1, 0)


@pytest.mark.parametrize("producer, answers", [("later", (1, 0)), ("gone", (0, 1))])
def test_without_a_row_a_shared_answer_stays_with_the_record_of_its_session_or_else_the_one_made_first(
        records, personal, producer, answers):
    _record(records, "later", [_answer("a", by=producer)], written_at=SINCE + 20)
    _record(personal, "earlier", [_answer("a", by=producer)], written_at=SINCE + 10)
    assert _answers_by_account() == answers


def test_a_record_that_holds_only_copies_is_no_session(records):
    _record(records, "first", [_answer("a", by="first")])
    _record(records, "copy", [_answer("a", by="first")])
    _record(records, "carried-on", [_answer("a", by="first"), _answer("b", by="carried-on")])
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


def test_a_model_without_a_price_of_a_known_family_is_counted_at_the_newest_of_it_and_named(records):
    _record(records, "one", [_answer("a", model="claude-opus-9-0")])
    prices = {**PRICES, "models": {**PRICES["models"], "claude-opus-5-6": PRICES["models"]["model-a"]}}
    found = account_cost("work", SINCE, UNTIL, prices)
    assert (found["usd"], found["unpriced_tokens"], found["usd_by_model"]) == (1.0, 0, {"claude-opus-9-0": 1.0})
    assert found["substituted_models"] == {"claude-opus-9-0": "claude-opus-5-6"}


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
    (tmp_path / "home" / ".claude" / "projects").rmdir()
    (tmp_path / "home" / ".claude" / "projects").symlink_to(records)
    assert (_cost()["usd"], _cost()["shared_with"]) == (1.0, ["personal"])
    assert (_cost("personal")["usd"], _cost("personal")["shared_with"]) == (1.0, ["work"])
